import logging
import time
import os

from pathlib import Path
from dotenv import load_dotenv

# =====================================================
# LOAD ENVIRONMENT VARIABLES
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env", override=True)


# =====================================================
# IMPORTS
# =====================================================

from fastapi import (
    FastAPI,
    UploadFile,
    File,
    Form,
    HTTPException,
    Depends
)

from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware

from starlette.middleware.sessions import SessionMiddleware

from sqlalchemy import text

# Authentication
from backend.auth_routes import (
    router as auth_router,
    get_current_user
)

# File routes and storage
from backend.file_routes import (
    router as file_router,
    store_uploaded_file,
    get_db
)

# Database
from backend.database import SessionLocal

# Chat history
from backend.chat_routes import router as chat_router

# Code tools (syntax check)
from backend.code_routes import router as code_router

# User settings, profile details, and admin
from backend.settings_routes import router as settings_router
from backend.profile_routes import router as profile_router
from backend.admin_routes import router as admin_router

# Work done without the model
from backend.local_tools import is_trivial_prompt
from backend.local_answers import find_local_answer
from backend.code_outline import python_outline
from backend.welcome import build_welcome

# Reply cache and usage control
from backend.reply_cache import (
    build_cache_key,
    get_cached_reply,
    store_cached_reply,
)
from backend.token_budget import estimate_tokens
from backend.usage_log import within_daily_limit, record_usage

# Local RAG (embeddings and vector search, no API call)
from backend.vector_store import _load as load_vector_store, index_file, search_file

# Coding agent (prompts and reply language)
from coding_agent import (
    prepare_agent_prompt,
    build_language_rule,
    REPLY_LANGUAGES
)

# File extraction
from rag_engine import extract_text, SUPPORTED_EXTENSIONS

# Gemini streaming with fallback and overload retry
from llm_service import open_stream_with_fallback


# =====================================================
# LOGGING
# =====================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

logger = logging.getLogger(__name__)


# =====================================================
# ENVIRONMENT CONFIGURATION
# =====================================================

JWT_SECRET_KEY = os.getenv(
    "JWT_SECRET_KEY",
    ""
).strip()

FRONTEND_URL = os.getenv(
    "FRONTEND_URL",
    "http://localhost:5173"
).strip().rstrip("/")

if not JWT_SECRET_KEY:
    raise RuntimeError(
        "JWT_SECRET_KEY is missing from root .env"
    )


# =====================================================
# ALLOWED MODELS (must match llm_service.AVAILABLE_MODELS)
# =====================================================

ALLOWED_MODELS = {
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-3.7-flash",
    "gemini-3.8-flash",
}


# =====================================================
# FASTAPI APPLICATION
# =====================================================

app = FastAPI(
    title="ZENEX",
    description="ZENEX - Intelligent AI Coding Assistant",
    version="1.0.0"
)


# =====================================================
# SESSION MIDDLEWARE
# =====================================================

app.add_middleware(
    SessionMiddleware,
    secret_key=JWT_SECRET_KEY,
    session_cookie="zenex_session",
    same_site="lax",
    https_only=False,
    max_age=600
)


# =====================================================
# CORS MIDDLEWARE
# =====================================================

app.add_middleware(
    CORSMiddleware,

    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],

    allow_credentials=True,

    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS"
    ],

    allow_headers=[
        "Authorization",
        "Content-Type",
        "Accept"
    ],

    # Lets the browser read these custom response headers
    expose_headers=[
        "X-Active-Model",
        "X-Fallback-Used",
        "X-Cache"
    ]
)


# =====================================================
# REGISTER ROUTERS
# =====================================================

app.include_router(auth_router)

app.include_router(file_router)

app.include_router(chat_router)

app.include_router(code_router)

app.include_router(settings_router)

app.include_router(profile_router)

app.include_router(admin_router)


# =====================================================
# HOME
# =====================================================

@app.get("/")
def home():

    return {
        "success": True,
        "message": "AI Coding Agent Backend Running",
        "version": "1.0.0"
    }


# =====================================================
# HEALTH CHECK
# =====================================================

@app.get("/health")
def health_check():

    return {
        "status": "healthy",
        "application": "AI Coding Agent"
    }


# =====================================================
# WELCOME (no model call)
# =====================================================

@app.get("/welcome")
def welcome(current_user=Depends(get_current_user)):

    return build_welcome(current_user["id"])


# =====================================================
# CONVERSATION HISTORY HELPER
# =====================================================

def get_conversation_history(
    conversation_id: int,
    user_id: int,
    db
):
    """
    Retrieve conversation history belonging to the
    authenticated user and selected conversation.
    """

    conversation = db.execute(
        text("""
            SELECT id
            FROM conversations
            WHERE id = :conversation_id
              AND user_id = :user_id
        """),
        {
            "conversation_id": conversation_id,
            "user_id": user_id
        }
    ).first()

    if not conversation:

        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    result = db.execute(
        text("""
            SELECT
                role,
                content
            FROM messages
            WHERE conversation_id = :conversation_id
              AND user_id = :user_id
            ORDER BY id ASC
        """),
        {
            "conversation_id": conversation_id,
            "user_id": user_id
        }
    )

    history = [
        dict(row)
        for row in result.mappings().all()
    ]

    logger.info(
        "Conversation history retrieved | "
        "Conversation=%s | Messages=%s",
        conversation_id,
        len(history)
    )

    return history


# =====================================================
# SAVE ASSISTANT REPLY (OWN DATABASE SESSION)
# =====================================================

def save_assistant_reply(
    conversation_id,
    user_id,
    content,
    model_name,
    response_time
):
    """
    Saves the assistant reply using its own database session.
    The request's session may already be closed once streaming
    has started, so this does not depend on it.
    """

    save_db = SessionLocal()

    try:

        save_db.execute(
            text("""
                INSERT INTO messages (
                    conversation_id,
                    user_id,
                    role,
                    content,
                    model_name,
                    response_time
                )
                VALUES (
                    :conversation_id,
                    :user_id,
                    'assistant',
                    :content,
                    :model_name,
                    :response_time
                )
            """),
            {
                "conversation_id": conversation_id,
                "user_id": user_id,
                "content": content,
                "model_name": model_name,
                "response_time": response_time,
            }
        )

        save_db.execute(
            text("""
                UPDATE conversations
                SET updated_at = CURRENT_TIMESTAMP
                WHERE id = :conversation_id
                  AND user_id = :user_id
            """),
            {
                "conversation_id": conversation_id,
                "user_id": user_id
            }
        )

        save_db.commit()

    except Exception:

        save_db.rollback()
        raise

    finally:

        save_db.close()


# =====================================================
# SHARED STREAM HEADERS
# =====================================================

def stream_headers(model_name, fallback_used, cache_status):

    return {
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
        "X-Active-Model": model_name,
        "X-Fallback-Used": "true" if fallback_used else "false",
        "X-Cache": cache_status,
    }


# =====================================================
# FIXED REPLY (no model call, saved to chat history)
# =====================================================

def fixed_reply(text_value, conversation_id, user_id, start_time):

    def generator():

        yield text_value

        try:

            save_assistant_reply(
                conversation_id=conversation_id,
                user_id=user_id,
                content=text_value,
                model_name="local",
                response_time=round(
                    time.perf_counter() - start_time,
                    2
                ),
            )

        except Exception:

            logger.exception(
                "Saving the fixed reply failed"
            )

    return StreamingResponse(
        generator(),
        media_type="text/plain",
        headers=stream_headers("local", False, "local"),
    )


# =====================================================
# CODING AGENT API
# =====================================================

@app.post("/coding-agent")
async def coding_agent_api(

    prompt: str = Form(...),

    mode: str = Form("generate"),

    model: str = Form("gemini-3.5-flash-lite"),

    auto_fallback: bool = Form(False),

    reply_language: str = Form("English"),

    conversation_id: int = Form(...),

    file: UploadFile | None = File(None),

    current_user: dict = Depends(get_current_user),

    db=Depends(get_db)

):

    try:

        start_time = time.perf_counter()

        logger.info(
            "Coding Agent request received"
        )

        # =================================================
        # USER AUTHENTICATION
        # =================================================

        user_id = current_user.get("id")

        if not user_id:

            raise HTTPException(
                status_code=401,
                detail="Invalid authentication token"
            )

        # =================================================
        # VALIDATE MODEL
        # =================================================

        if model not in ALLOWED_MODELS:

            raise HTTPException(
                status_code=400,
                detail="Unsupported model selected."
            )

        # =================================================
        # VALIDATE REPLY LANGUAGE
        # =================================================

        if reply_language not in REPLY_LANGUAGES:

            raise HTTPException(
                status_code=400,
                detail="Unsupported reply language."
            )

        # =================================================
        # VALIDATE QUESTION
        # =================================================

        if not prompt or not prompt.strip():

            raise HTTPException(
                status_code=400,
                detail="Prompt cannot be empty"
            )

        prompt = prompt.strip()

        # =================================================
        # NO-MODEL SHORTCUTS (checked in this order)
        # =================================================

        # 1. Greetings and very short input
        if not file and is_trivial_prompt(prompt):

            return fixed_reply(
                "Hi! Tell me what code you need help with, "
                "and I'll get started.",
                conversation_id,
                user_id,
                start_time,
            )

        # 2. Common questions from the lookup table
        if not file:

            local_answer = find_local_answer(prompt)

            if local_answer:

                return fixed_reply(
                    local_answer,
                    conversation_id,
                    user_id,
                    start_time,
                )

        # 3. Explain of pasted Python: show the outline only.
        #    "Explain more" in the text means the user asked for the full model answer.
        if not file and mode == "explain" and "explain more" not in prompt.lower():

            outline = python_outline(prompt)

            if outline:

                return fixed_reply(
                    outline + "\n\nClick 'Explain more' for a full walkthrough.",
                    conversation_id,
                    user_id,
                    start_time,
                )

        # =================================================
        # FETCH CONVERSATION HISTORY
        # =================================================

        conversation_history = get_conversation_history(
            conversation_id=conversation_id,
            user_id=user_id,
            db=db
        )

        # The frontend saves the user's message before calling
        # this route, so it is already the last history entry.
        # Remove it here, because the prompt already includes it.
        if (
            conversation_history
            and conversation_history[-1]["role"] == "user"
            and conversation_history[-1]["content"].strip() == prompt
        ):
            conversation_history = conversation_history[:-1]

        # =================================================
        # UPLOADED FILE CONTEXT
        # =================================================

        uploaded_context = ""

        if file:

            filename = os.path.basename(
                file.filename or "uploaded_file"
            )

            extension = Path(filename).suffix.lower()

            if extension not in SUPPORTED_EXTENSIONS:

                raise HTTPException(
                    status_code=400,
                    detail=f"Unsupported file format: {extension}"
                )

            file_content = await file.read()

            if not file_content:

                raise HTTPException(
                    status_code=400,
                    detail="Uploaded file is empty."
                )

            file_data = store_uploaded_file(
                user_id=user_id,
                filename=filename,
                file_content=file_content,
                db=db
            )

            stored_path = Path(
                file_data["file_path"]
            )

            if not stored_path.exists():

                raise HTTPException(
                    status_code=500,
                    detail="Uploaded file could not be located."
                )

            uploaded_context = extract_text(
                stored_path
            )

            if not uploaded_context.strip():

                raise HTTPException(
                    status_code=400,
                    detail="No readable content found in uploaded file."
                )

            logger.info(
                "File content extracted | Filename=%s | Characters=%s",
                filename,
                len(uploaded_context)
            )

            # RAG: index the file locally, then keep only the matching chunks.
            # Optimize and Convert need the whole code, so they skip retrieval.
            file_id = file_data["file_id"]

            try:

                index_file(user_id, file_id, uploaded_context)

                if mode.lower() not in ("optimize", "convert"):

                    relevant = search_file(
                        user_id,
                        file_id,
                        prompt,
                        top_k=4
                    )

                    if relevant.strip():
                        uploaded_context = relevant

            except Exception:

                logger.exception(
                    "RAG indexing failed, using the full file text"
                )

        # =================================================
        # PREPARE AGENT PROMPT WITH HISTORY
        # =================================================

        final_prompt = prepare_agent_prompt(
            question=prompt,
            mode=mode,
            uploaded_context=uploaded_context,
            conversation_history=conversation_history
        )

        # Adds the reply language instruction. Empty for English.
        final_prompt = final_prompt + build_language_rule(reply_language)

        logger.info(
            "Agent prompt prepared | "
            "History messages=%s | Reply language=%s",
            len(conversation_history),
            reply_language
        )

        # =================================================
        # REPLY CACHE (skip Gemini for an identical recent request)
        # =================================================

        cache_key = build_cache_key(final_prompt, model)

        cached = get_cached_reply(cache_key)

        if cached:

            logger.info(
                "Cache hit | Conversation=%s | Model=%s",
                conversation_id,
                cached["model_name"]
            )

            def cached_generator():

                yield cached["content"]

                try:

                    save_assistant_reply(
                        conversation_id=conversation_id,
                        user_id=user_id,
                        content=cached["content"],
                        model_name=cached["model_name"],
                        response_time=round(
                            time.perf_counter() - start_time,
                            2
                        ),
                    )

                except Exception:

                    logger.exception(
                        "Saving the cached reply failed"
                    )

            return StreamingResponse(
                cached_generator(),
                media_type="text/plain",
                headers=stream_headers(
                    cached["model_name"],
                    False,
                    "hit"
                ),
            )

        # =================================================
        # DAILY TOKEN LIMIT (checked before any model call)
        # =================================================

        estimated_input = estimate_tokens(final_prompt)

        if not within_daily_limit(user_id, estimated_input):

            raise HTTPException(
                status_code=429,
                detail="Daily token limit reached. Try again tomorrow."
            )

        # =================================================
        # OPEN STREAM (retries overloaded models, then falls back)
        # =================================================

        try:

            stream_info = open_stream_with_fallback(
                prompt=final_prompt,
                selected_model=model,
                auto_fallback=auto_fallback,
                mode=mode,
            )

        except RuntimeError:

            raise HTTPException(
                status_code=503,
                detail="All models failed to respond. Please try again."
            )

        active_model = stream_info["active_model"]
        fallback_used = stream_info["fallback_used"]

        # =================================================
        # STREAM RESPONSE
        # =================================================

        def response_generator():

            full_response = ""

            try:

                for chunk in stream_info["stream"]:

                    if not chunk:
                        continue

                    full_response += chunk

                    yield chunk

            except Exception:

                logger.exception(
                    "Streaming failed"
                )

                yield "\n\nError: The response stopped early."
                return

            # The reply is already streamed. Saving happens separately,
            # so a save problem is logged instead of replacing the reply.
            if full_response.strip():

                try:

                    save_assistant_reply(
                        conversation_id=conversation_id,
                        user_id=user_id,
                        content=full_response,
                        model_name=active_model,
                        response_time=round(
                            time.perf_counter() - start_time,
                            2
                        ),
                    )

                    # Cache and usage run only after a successful save
                    store_cached_reply(
                        cache_key,
                        active_model,
                        full_response,
                    )

                    record_usage(
                        user_id=user_id,
                        conversation_id=conversation_id,
                        model_name=active_model,
                        mode=mode,
                        input_tokens=estimated_input,
                        output_tokens=estimate_tokens(full_response),
                    )

                    logger.info(
                        "Reply saved | Conversation=%s | Model=%s",
                        conversation_id,
                        active_model,
                    )

                except Exception:

                    logger.exception(
                        "Saving the assistant reply failed"
                    )

        return StreamingResponse(
            response_generator(),
            media_type="text/plain",
            headers=stream_headers(
                active_model,
                fallback_used,
                "miss"
            ),
        )

    except HTTPException:

        raise

    except Exception as e:

        logger.exception(
            "Coding Agent failed"
        )

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# =====================================================
# STARTUP EVENT
# =====================================================

@app.on_event("startup")
async def startup_event():

    logger.info(
        "=========================================="
    )

    logger.info(
        "ZENEX Backend Started Successfully"
    )

    logger.info(
        "Model-call reduction: local shortcuts, reply cache, daily limit, local RAG: Enabled"
    )

    # Load the local embedding model before the first request,
    # so the first upload is not slow and no load happens mid-request
    try:
        load_vector_store()
    except Exception:
        logger.exception(
            "Vector store could not be loaded at startup"
        )

    logger.info(
        "Frontend: %s",
        FRONTEND_URL
    )

    logger.info(
        "=========================================="
    )