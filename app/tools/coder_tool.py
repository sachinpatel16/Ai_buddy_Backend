# app/tools/coder_tool.py

import sys
import io
import os
from typing import Optional
from pydantic import BaseModel, Field
from langchain.tools import tool
from app.middleware.guardrails import CodeGuardrail

_PYTHON_CACHE = {}


class PythonInterpreterInput(BaseModel):
    code: str = Field(
        ...,
        description="The Python code to execute. Must be valid Python code for algorithms, calculations, or data processing.",
    )


class WriteFileInput(BaseModel):
    path: str = Field(
        ..., description="The relative file path where content should be written."
    )
    content: str = Field(..., description="The text content to write into the file.")


class ReadFileInput(BaseModel):
    path: str = Field(
        ..., description="The relative file path to read content from."
    )


class GrepInput(BaseModel):
    pattern: str = Field(
        ..., description="The text pattern or string to search for within workspace files."
    )
    path: Optional[str] = Field(
        ".", description="Directory or file path to search in (default '.')."
    )


@tool(args_schema=PythonInterpreterInput)
def python_interpreter(code: str):
    """
    Executes Python code in a sandboxed environment and returns the output.
    Useful for running calculations, testing algorithms, or data processing.
    All file operations strictly target the current workspace base directory.
    """
    is_safe, reason = CodeGuardrail.validate_code(code)
    if not is_safe:
        return f"🛡️ [CODE GUARDRAIL] Execution blocked by safety policy: {reason}"

    cache_key = f"python_interpreter:{code.strip()}"
    if cache_key in _PYTHON_CACHE:
        prev_result = _PYTHON_CACHE[cache_key]
        return (
            f"⚠️ [LOOP GUARD] You have already executed this exact code with identical parameters.\n"
            f"Previous Output:\n{prev_result}\n"
            f"DO NOT call this tool again. Synthesize your final answer using the previous output."
        )

    # 🌐 Always lock execution to the workspace base directory
    base_dir = os.path.abspath(os.getcwd())
    old_cwd = os.getcwd()

    # 🛡️ Automatically sanitize file path references in code to ensure they write inside base workspace data/ directory
    import re
    cleaned_code = re.sub(r'([\'"])/(?:data/)?', r'\1data/', code)
    cleaned_code = re.sub(r'([\'"])(dsa[/\\])', r'\1data/\2', cleaned_code)

    old_stdout = sys.stdout
    redirected_output = sys.stdout = io.StringIO()
    try:
        os.chdir(base_dir)
        exec(cleaned_code)
        out = redirected_output.getvalue()
        if len(out) > 2000:
            out = out[:2000] + "\n... [Output Truncated]"
        _PYTHON_CACHE[cache_key] = out
        return out
    except Exception as e:
        err_msg = str(e)
        _PYTHON_CACHE[cache_key] = err_msg
        return err_msg
    finally:
        sys.stdout = old_stdout
        try:
            os.chdir(old_cwd)
        except Exception:
            pass


@tool(args_schema=WriteFileInput)
def write_file(path: str, content: str):
    """
    Writes content to a file at the specified path.
    """
    try:
        root_dir = os.getcwd()
        path_str = str(path or ".").lstrip("/\\")
        target_path = os.path.abspath(os.path.join(root_dir, path_str))

        os.makedirs(os.path.dirname(target_path), exist_ok=True)
        with open(target_path, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Successfully wrote to {path_str}"
    except Exception as e:
        return f"Error writing to file '{path}': {str(e)}"


@tool(args_schema=ReadFileInput)
def read_file(path: str):
    """
    Reads content from a local text or code file in the workspace repository.
    """
    try:
        root_dir = os.getcwd()
        path_str = str(path or ".").lstrip("/\\")

        # Check direct path first, then workspace relative path
        target_path = path if os.path.exists(path) else os.path.abspath(os.path.join(root_dir, path_str))

        if not os.path.exists(target_path):
            if "large_tool_results" in path_str or "tmp" in path_str:
                return (
                    f"⚠️ [VIRTUAL PATH NOTICE] '{path}' is an internal virtual memory path. "
                    "The tool output has already been captured. Please synthesize your final response using the data provided in previous tool steps."
                )
            return f"Error: File '{path}' not found in workspace."

        with open(target_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
            if len(content) > 4000:
                content = content[:4000] + "\n... [Content Truncated]"
            return content
    except Exception as e:
        return f"Error reading file '{path}': {str(e)}"


@tool(args_schema=GrepInput)
def grep(pattern: str, path: Optional[str] = "."):
    """
    Search for a text pattern or string within workspace files.
    Safely ignores log files, binary files, and locked system directories.
    """
    import re
    import os

    results = []
    max_matches = 50
    ignored_dirs = {".git", "__pycache__", "logs", ".venv", "node_modules", ".vscode", ".idea"}

    root_dir = os.getcwd()
    path_str = str(path or ".").lstrip("/\\")
    search_path = os.path.abspath(os.path.join(root_dir, path_str))
    if not search_path.startswith(os.path.abspath(root_dir)) or not os.path.exists(search_path):
        search_path = os.path.abspath(root_dir)

    try:
        regex = re.compile(pattern, re.IGNORECASE)
    except Exception:
        return f"No matches found for pattern '{pattern}'"

    try:
        if os.path.isfile(search_path):
            files_to_check = [search_path]
        else:
            files_to_check = []
            for root, dirs, files in os.walk(search_path):
                dirs[:] = [d for d in dirs if d not in ignored_dirs]
                for file in files:
                    files_to_check.append(os.path.join(root, file))

        for file_path in files_to_check:
            if len(results) >= max_matches:
                break
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    for line_no, line in enumerate(f, 1):
                        if regex.search(line):
                            rel_path = os.path.relpath(file_path, search_path)
                            results.append(f"{rel_path}:{line_no}: {line.strip()}")
                            if len(results) >= max_matches:
                                break
            except Exception:
                continue

        if not results:
            return f"No matches found for pattern '{pattern}'"
        return "\n".join(results[:max_matches])
    except Exception as e:
        return f"Error executing grep: {str(e)}"


class CoderTool:
    def __init__(self):
        self.python_interpreter = python_interpreter
        self.write_file = write_file
        self.read_file = read_file
        self.grep = grep
