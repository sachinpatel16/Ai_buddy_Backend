# app/middleware/guardrails.py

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
    def sanitize(cls, content: str, is_chunk: bool = False) -> str:
        if not content:
            return content

        sanitized = content
        # 1. Strip internal reasoning/thinking tags (e.g. <think>...</think>)
        sanitized = re.sub(r"<think>[\s\S]*?</think>", "", sanitized)
        if not is_chunk:
            sanitized = sanitized.strip()

        # 2. Redact sensitive API keys
        for pattern, replacement in cls.SECRET_REGEXES:
            sanitized = re.sub(pattern, replacement, sanitized)

        return sanitized
