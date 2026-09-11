# app/middleware/code_interpreter.py

import logging
from typing import Optional, Any
from app.middleware.rubric import get_rubric_middleware

logger = logging.getLogger(__name__)

try:
    from langchain_quickjs import CodeInterpreterMiddleware
except ImportError:
    CodeInterpreterMiddleware = None
    logger.warning("langchain_quickjs package is not installed; CodeInterpreterMiddleware will not be loaded.")


def get_agent_middleware(rubric_model: Optional[Any] = None) -> list:
    """
    Returns configured middleware instances (CodeInterpreterMiddleware, RubricMiddleware) for create_deep_agent.
    """
    middleware_list = []

    # 1. QuickJS Code Interpreter Middleware
    if CodeInterpreterMiddleware is not None:
        try:
            middleware_list.append(CodeInterpreterMiddleware())
            logger.info("CodeInterpreterMiddleware initialized successfully.")
        except Exception as e:
            logger.error(f"Failed to initialize CodeInterpreterMiddleware: {e}")

    # 2. Rubric Self-Evaluation Middleware
    rubric_mw = get_rubric_middleware(model=rubric_model)
    if rubric_mw is not None:
        middleware_list.append(rubric_mw)

    return middleware_list
