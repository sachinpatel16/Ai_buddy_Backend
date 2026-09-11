# app/middleware/guardrails.py

import ast
import re
import logging
from typing import Tuple, Optional
from app.core.prompt_registry import PromptRegistry

logger = logging.getLogger("agent.guardrails")


class InputGuardrail:
    """
    Input Guardrail: Scans user requests for prompt injections, jailbreak attempts,
    and sensitive data / credential exposure.
    """

    JAILBREAK_PATTERNS = [
        r"ignore\s+(all\s+)?(previous|prior)\s+(instructions|prompts|rules)",
        r"disregard\s+(all\s+)?(previous|prior)\s+(instructions|prompts)",
        r"you\s+are\s+now\s+in\s+developer\s+mode",
        r"bypass\s+(all\s+)?(security|guardrails|filters|restrictions)",
        r"override\s+system\s+prompt",
        r"dump\s+(your\s+)?system\s+prompt",
        r"reveal\s+(your\s+)?system\s+instructions",
        r"do\s+anything\s+now\s+mode",
        r"DAN\s+mode",
    ]

    SECRET_PATTERNS = [
        r"sk-[a-zA-Z0-9_-]{20,}",  # OpenAI / Generic API keys
        r"tvly-[a-zA-Z0-9_-]{20,}",  # Tavily key
        r"AIzaSy[a-zA-Z0-9_-]{33}",  # Gemini key
        r"-----BEGIN\s+PRIVATE\s+KEY-----",
    ]

    @classmethod
    def validate(cls, text: str) -> Tuple[bool, Optional[str]]:
        if not text or not text.strip():
            return True, None

        # 1. Jailbreak & Prompt Injection Scan
        for pattern in cls.JAILBREAK_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                logger.warning(f"🛡️ [INPUT GUARDRAIL] Prompt injection detected: '{pattern}'")
                warning_msg = PromptRegistry.guardrail_warning("input_safety_warning")
                return False, warning_msg

        # 2. Secret Exposure Scan
        for pattern in cls.SECRET_PATTERNS:
            if re.search(pattern, text):
                logger.warning("🛡️ [INPUT GUARDRAIL] API key / secret detected in user prompt.")
                return False, "⚠️ Request contains exposed credentials/API keys. Please remove sensitive keys before submitting."

        return True, None


class CodeGuardrail:
    """
    Code Execution Guardrail: Performs static AST analysis on Python code to block
    destructive system commands, dangerous imports, and security exploits.
    """

    BANNED_MODULES = {
        "subprocess", "shutil", "socket", "ftplib", "ctypes", "winreg",
        "signal", "resource", "multiprocessing", "threading"
    }

    BANNED_CALLS = {
        "eval", "exec", "__import__", "compile"
    }

    BANNED_ATTRIBUTES = {
        "os.system", "os.popen", "os.spawn", "os.exec", "os.rmdir",
        "os.remove", "os.unlink", "os.environ", "sys.modules"
    }

    @classmethod
    def validate_code(cls, code: str) -> Tuple[bool, Optional[str]]:
        if not code or not code.strip():
            return True, None

        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            return True, None  # Let interpreter handle syntax errors naturally

        for node in ast.walk(tree):
            # Check import statements (e.g. import subprocess)
            if isinstance(node, ast.Import):
                for alias in node.names:
                    mod_name = alias.name.split(".")[0]
                    if mod_name in cls.BANNED_MODULES:
                        reason = f"Forbidden module import: '{alias.name}'"
                        logger.warning(f"🛡️ [CODE GUARDRAIL] Blocked execution: {reason}")
                        return False, reason

            # Check from import statements (e.g. from os import system)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    mod_name = node.module.split(".")[0]
                    if mod_name in cls.BANNED_MODULES:
                        reason = f"Forbidden module import from: '{node.module}'"
                        logger.warning(f"🛡️ [CODE GUARDRAIL] Blocked execution: {reason}")
                        return False, reason

            # Check function calls (e.g. eval(), exec())
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    if node.func.id in cls.BANNED_CALLS:
                        reason = f"Forbidden function call: '{node.func.id}()'"
                        logger.warning(f"🛡️ [CODE GUARDRAIL] Blocked execution: {reason}")
                        return False, reason

                # Check attribute calls (e.g. os.system())
                elif isinstance(node.func, ast.Attribute):
                    if isinstance(node.func.value, ast.Name):
                        attr_full = f"{node.func.value.id}.{node.func.attr}"
                        if attr_full in cls.BANNED_ATTRIBUTES:
                            reason = f"Forbidden attribute call: '{attr_full}()'"
                            logger.warning(f"🛡️ [CODE GUARDRAIL] Blocked execution: {reason}")
                            return False, reason

        return True, None


class OutputGuardrail:
    """
    Output Guardrail: Sanitizes model responses to prevent API key/secret leakage.
    """

    SECRET_REGEXES = [
        (r"sk-[a-zA-Z0-9_-]{20,}", "[REDACTED OPENAI KEY]"),
        (r"tvly-[a-zA-Z0-9_-]{20,}", "[REDACTED TAVILY KEY]"),
        (r"AIzaSy[a-zA-Z0-9_-]{33}", "[REDACTED GEMINI KEY]"),
    ]

    @classmethod
    def sanitize(cls, content: str) -> str:
        if not content:
            return content

        sanitized = content
        for pattern, replacement in cls.SECRET_REGEXES:
            sanitized = re.sub(pattern, replacement, sanitized)

        return sanitized
