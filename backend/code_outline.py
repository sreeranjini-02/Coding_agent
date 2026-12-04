import ast
import re


# Matches a fenced code block with an optional language name
FENCE = re.compile(r"```[a-zA-Z0-9_+-]*\s*\n([\s\S]*?)```")


def extract_python_source(text):
    """
    Returns the Python code to analyse.
    If the text has fenced code blocks, the first one is used.
    Otherwise the whole text is used.
    """
    match = FENCE.search(text or "")

    if match:
        return match.group(1)

    return text or ""


def python_outline(text):
    """
    Lists the imports, classes, methods, and functions in Python code.
    Returns a text outline, or None if the code cannot be parsed.
    No model call is made.
    """
    source = extract_python_source(text)

    if not source.strip():
        return None

    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None

    lines = []

    for node in tree.body:

        if isinstance(node, ast.Import):
            names = ", ".join(alias.name for alias in node.names)
            lines.append(f"Import: {names}")

        elif isinstance(node, ast.ImportFrom):
            names = ", ".join(alias.name for alias in node.names)
            lines.append(f"Import from {node.module}: {names}")

        elif isinstance(node, ast.ClassDef):
            lines.append(f"Class {node.name} (line {node.lineno})")

            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    args = ", ".join(arg.arg for arg in item.args.args)
                    lines.append(f"  Method {item.name}({args}) (line {item.lineno})")

        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = ", ".join(arg.arg for arg in node.args.args)
            lines.append(f"Function {node.name}({args}) (line {node.lineno})")

    if not lines:
        return None

    total_lines = sum(1 for line in source.splitlines() if line.strip())
    lines.append(f"Non-empty lines: {total_lines}")

    return "\n".join(lines)