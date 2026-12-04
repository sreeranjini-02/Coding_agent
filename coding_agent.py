import logging
import time

from llm_service import generate_response

from rag_engine import (
    retrieve_context,
    get_file_content
)

from backend.token_budget import compact_history
from backend.file_retrieval import select_relevant_text

logger = logging.getLogger(__name__)


# --------------------------------------------------
# RESPONSE STYLE (sent with every call, so kept short)
# --------------------------------------------------

RESPONSE_STYLE = """
Rules:
1. Reply in clear, simple language.
2. Put all code in fenced blocks with the language name.
3. Do not invent data. If something is missing, say so.
4. Do not repeat the question.
5. Use earlier messages when the user says "it", "this", or "above".
"""


# --------------------------------------------------
# OPTIMIZATION INSTRUCTIONS
# --------------------------------------------------

OPTIMIZE_INSTRUCTIONS = """
You are a code optimizer. Your main goal is to make the code SHORTER
and faster while keeping the same behavior.

RULES:

1. Return fewer lines than the original whenever possible.
2. Keep every function, class, and feature that exists in the original.
   Do not remove required behavior.
3. Do NOT add anything that was not in the original:
   no new tests, no example usage, no __main__ blocks, no new functions,
   no docstrings, and no comments except one short line where essential.
4. Remove duplicate logic, unused variables, unused imports,
   and redundant conditions.
5. Combine repeated loops or calculations where that reduces code.
6. Keep the same function names, inputs, and outputs.
7. Never use placeholders such as "..." and never cut the code short.

OUTPUT FORMAT (keep it brief):

## Optimized Code

The complete optimized code in one code block with the correct language.

## Summary

- Original lines: number of non-empty lines in the original
- Optimized lines: number of non-empty lines in the optimized code
- Reduction: percentage
- 3 to 5 short bullet points naming the main changes

Do not write long explanations.
Do not claim speed improvements unless benchmark data was provided.
"""


# --------------------------------------------------
# REPLY LANGUAGE
# --------------------------------------------------

REPLY_LANGUAGE_INFO = {
    "English": {
        "native": "English",
        "script": "Latin (English)",
    },
    "Tamil": {
        "native": "தமிழ்",
        "script": "Tamil script",
    },
    "Hindi": {
        "native": "हिन्दी",
        "script": "Devanagari script",
    },
    "Telugu": {
        "native": "తెలుగు",
        "script": "Telugu script",
    },
    "Malayalam": {
        "native": "മലയാളം",
        "script": "Malayalam script",
    },
    "Kannada": {
        "native": "ಕನ್ನಡ",
        "script": "Kannada script",
    },
}

REPLY_LANGUAGES = set(REPLY_LANGUAGE_INFO.keys())

# One short sample sentence per language, so the model sees the exact script
REPLY_LANGUAGE_SAMPLES = {
    "Tamil": "இது ஒரு எளிய விளக்கம்.",
    "Hindi": "यह एक सरल व्याख्या है।",
    "Telugu": "ఇది ఒక సులభమైన వివరణ.",
    "Malayalam": "ഇതൊരു ലളிതമായ വിവരണമാണ്.",
    "Kannada": "ಇದು ಒಂದು ಸರಳ ವಿವರಣೆ.",
}


def build_language_rule(reply_language="English"):
    """
    Returns an extra instruction for non-English replies.
    Names the language and its script, gives a sample sentence,
    and forbids the other languages, because the model often mixes
    up related South Indian languages.
    Code, identifiers, and code comments stay in English.
    Required section headings stay in English so Optimize output
    and Show Diff still work.
    """

    if reply_language not in REPLY_LANGUAGES or reply_language == "English":
        return ""

    info = REPLY_LANGUAGE_INFO[reply_language]

    others = [
        name for name in sorted(REPLY_LANGUAGES)
        if name not in ("English", reply_language)
    ]

    sample = REPLY_LANGUAGE_SAMPLES.get(reply_language, "")

    return f"""

REPLY LANGUAGE RULE (mandatory):

Write all explanations, summaries, and descriptive text in
{reply_language} ({info["native"]}) using {info["script"]} only.

Example of the correct script: "{sample}"

Do NOT write in {", ".join(others)}, even though they are related languages.
Do NOT write explanations in English. Only code, identifiers, and code
comments stay in English.
If a word has no common {reply_language} equivalent, keep the English word
inside the {reply_language} sentence.

Keep these section headings exactly in English: "Optimized Code", "Summary",
"Improvements Made", and "Performance Notes".
"""


# --------------------------------------------------
# MODE INSTRUCTIONS
# --------------------------------------------------

MODE_INSTRUCTIONS = {

    "generate": """
You are an AI Coding Assistant.
Generate code when the user requests programming implementation.
Answer normal questions naturally without unnecessary code.
""",

    "debug": """
You are an expert debugging assistant.
Identify errors and explain solutions.
Use previous code and conversation history when debugging.
Provide corrected code when needed.
""",

    "explain": """
You are a code explanation assistant.
Explain code in simple natural language.
Use the previous code when the user refers to it.
Do not rewrite the entire code unless requested.
""",

    "review": """
You are a professional code reviewer.
Identify code issues, security concerns, and improvements.
Use previous code when the user refers to an earlier solution.
""",

    "optimize": OPTIMIZE_INSTRUCTIONS,

    "tests": """
You are a software testing assistant.
Generate test cases and testing code when requested.
Use the previous code as context when relevant.
""",

    "convert": """
You are a code conversion assistant.
Convert code between programming languages when requested.
Use the previous code when the user refers to an earlier solution.
"""
}


# --------------------------------------------------
# CONTEXT FORMATTER
# --------------------------------------------------

def format_context(context):

    if not context:
        return ""

    if isinstance(context, str):
        return context

    if isinstance(context, list):

        formatted = []

        for item in context:

            if isinstance(item, dict):

                content = (
                    item.get("content")
                    or item.get("text")
                    or item.get("document")
                    or ""
                )

                if content:
                    formatted.append(str(content))

            else:
                formatted.append(str(item))

        return "\n\n".join(formatted)

    return str(context)


# --------------------------------------------------
# CONVERSATION HISTORY (token budget)
# --------------------------------------------------

def format_conversation_history(
    conversation_history=None,
    max_tokens=1500
):
    """
    Keeps the newest messages in full, shortens older code blocks,
    and drops the oldest messages once the token budget is reached.
    """

    if not conversation_history or not isinstance(conversation_history, list):
        return ""

    messages = [
        {
            "role": str(item.get("role", "")).lower().strip(),
            "content": str(item.get("content", "")).strip(),
        }
        for item in conversation_history
        if isinstance(item, dict)
    ]

    messages = [
        m for m in messages
        if m["role"] in ("user", "assistant") and m["content"]
    ]

    compact = compact_history(messages, max_tokens=max_tokens)

    return "\n\n".join(
        f"{'User' if m['role'] == 'user' else 'Assistant'}: {m['content']}"
        for m in compact
    )


# --------------------------------------------------
# CONTEXT PREPARATION
# --------------------------------------------------

def prepare_agent_prompt(
    question,
    mode="generate",
    uploaded_context="",
    file_ids=None,
    conversation_history=None
):

    question = question.strip()

    mode_instruction = MODE_INSTRUCTIONS.get(
        mode.lower(),
        MODE_INSTRUCTIONS["generate"]
    )

    rag_context = ""

    # ----------------------------------------------
    # CONVERSATION HISTORY (budgeted)
    # ----------------------------------------------

    history_text = format_conversation_history(
        conversation_history
    )

    # ----------------------------------------------
    # GET CONTEXT FROM SELECTED FILES
    # ----------------------------------------------

    if file_ids:

        try:

            rag_context = retrieve_context(
                question=question,
                file_ids=file_ids,
                top_k=4
            )

        except Exception as error:

            logger.warning(
                "File RAG retrieval failed: %s",
                error
            )

    # ----------------------------------------------
    # GET FULL CONTENT FOR DATA FILES
    # ----------------------------------------------

    full_file_context = ""

    if file_ids:

        try:

            full_file_context = get_file_content(
                file_ids
            )

        except Exception as error:

            logger.warning(
                "Full file retrieval failed: %s",
                error
            )

    # ----------------------------------------------
    # FORMAT CONTEXT
    # ----------------------------------------------

    uploaded_context = format_context(uploaded_context)
    full_file_context = format_context(full_file_context)
    rag_context = format_context(rag_context)

    # ----------------------------------------------
    # CONTEXT PRIORITY
    # ----------------------------------------------

    if uploaded_context:

        context = uploaded_context

    elif full_file_context:

        context = full_file_context

    elif rag_context:

        context = rag_context

    else:

        context = ""

    # ----------------------------------------------
    # FILE TEXT SIZE
    # Optimize and Convert need the whole code, so they keep 30,000.
    # Other tools get only the parts that match the question.
    # ----------------------------------------------

    if context:

        if mode.lower() in ("optimize", "convert"):
            context = context[:30000]

        else:
            context = select_relevant_text(
                context,
                question,
                budget_chars=6000
            )

    # ----------------------------------------------
    # HISTORY SECTION
    # ----------------------------------------------

    history_section = (
        history_text
        if history_text
        else "No previous messages in this conversation."
    )

    # ----------------------------------------------
    # OPTIMIZATION MODE
    # ----------------------------------------------

    if mode.lower() == "optimize":

        final_prompt = f"""
{RESPONSE_STYLE}

OPTIMIZATION TASK:

{OPTIMIZE_INSTRUCTIONS}

PREVIOUS CONVERSATION:

{history_section}

UPLOADED FILE CONTEXT:

{context if context else "No uploaded file context available."}

CURRENT USER REQUEST:

{question}

RULES FOR THIS REQUEST:

- If the user provides code, optimize that code.
- If the user refers to code from previous messages, use that code.
- If the user uploads a code file, optimize the uploaded code.
- Preserve original functionality.
- Return the complete optimized code, and keep it as short as possible.
- Report actual line counts based on the original and optimized code.
- Do not invent performance measurements.
"""

        return final_prompt

    # ----------------------------------------------
    # NORMAL MODES
    # ----------------------------------------------

    final_prompt = f"""
{RESPONSE_STYLE}

CURRENT MODE:

{mode_instruction}

PREVIOUS CONVERSATION:

{history_section}

UPLOADED FILE CONTEXT:

{context if context else "No uploaded file context available."}

CURRENT USER QUESTION:

{question}

RULES FOR THIS REQUEST:

- Use earlier messages when the user refers to previous code.
- Do not invent values, and say when information is missing.
- If uploaded data is available, use it before general knowledge.
"""

    return final_prompt


# --------------------------------------------------
# MAIN CODING AGENT (non-streaming helper)
# --------------------------------------------------

def run_coding_agent(
    question,
    selected_model="gemini-3.5-flash-lite",
    auto_fallback=False,
    file_ids=None,
    mode="generate",
    uploaded_context="",
    conversation_history=None,
    reply_language="English"
):

    start_time = time.perf_counter()

    try:

        if not question or not question.strip():

            return {
                "response": "Please enter your question.",
                "active_model": selected_model,
                "fallback_used": False,
                "errors": [],
                "response_time": 0
            }

        question = question.strip()

        final_prompt = prepare_agent_prompt(
            question=question,
            mode=mode,
            uploaded_context=uploaded_context,
            file_ids=file_ids,
            conversation_history=conversation_history
        )

        final_prompt = final_prompt + build_language_rule(reply_language)

        result = generate_response(
            prompt=final_prompt,
            selected_model=selected_model,
            auto_fallback=auto_fallback,
            context="",
            mode=mode
        )

        if isinstance(result, dict):

            answer = result.get("response", "Unable to generate a response.")
            active_model = result.get("active_model", selected_model)
            fallback_used = result.get("fallback_used", False)
            errors = result.get("errors", [])

        else:

            answer = str(result)
            active_model = selected_model
            fallback_used = False
            errors = []

        total_time = round(time.perf_counter() - start_time, 2)

        logger.info(
            "Coding Agent completed | Model=%s | Total=%ss",
            active_model,
            total_time
        )

        return {
            "response": answer,
            "active_model": active_model,
            "fallback_used": fallback_used,
            "errors": errors,
            "response_time": total_time
        }

    except Exception as error:

        logger.exception(
            "Coding Agent execution failed"
        )

        return {
            "response": (
                "Unable to process your request. "
                "Please try again."
            ),
            "active_model": selected_model,
            "fallback_used": False,
            "errors": [str(error)],
            "response_time": round(
                time.perf_counter() - start_time,
                2
            )
        }