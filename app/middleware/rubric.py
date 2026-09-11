# app/middleware/rubric.py

import logging
from typing import Any, Callable, Dict, Optional
from app.core.logger import setup_logger

logger = setup_logger()

try:
    from deepagents import RubricMiddleware
except ImportError:
    try:
        from deepagents.middleware.rubric import RubricMiddleware
    except ImportError:
        RubricMiddleware = None
        logger.warning(
            "RubricMiddleware is not available in current deepagents package version (requires deepagents>=0.6.5)."
        )


def log_rubric_evaluation(evaluation: Dict[str, Any]) -> None:
    """
    Callback function invoked after each grading iteration by RubricMiddleware.
    """
    run_id = evaluation.get("grading_run_id", "unknown")
    iteration = evaluation.get("iteration", 0)
    result = evaluation.get("result", "unknown")
    explanation = evaluation.get("explanation", "")
    criteria = evaluation.get("criteria", [])

    log_msg = f"📊 [RUBRIC EVALUATION] Iteration {iteration} (Run: {run_id}): Status = '{result}'"
    if explanation:
        log_msg += f" | Explanation: {explanation}"
    logger.info(log_msg)

    if criteria:
        for idx, item in enumerate(criteria, 1):
            c_name = item.get("name", f"Criterion {idx}")
            passed = item.get("passed", False)
            gap = item.get("gap", "")
            if passed:
                logger.info(f"   ✅ {c_name}: PASSED")
            else:
                logger.warning(f"   ❌ {c_name}: FAILED - Gap: {gap}")


from app.core.model_provider import ModelProvider

def get_rubric_middleware(
    model: Optional[Any] = None,
    max_iterations: int = 3,
    on_evaluation: Optional[Callable] = None,
) -> Optional[Any]:
    """
    Factory function to instantiate RubricMiddleware with evaluation logging callback.
    """
    if RubricMiddleware is None:
        return None

    eval_callback = on_evaluation or log_rubric_evaluation
    eval_model = model or ModelProvider.get_model()

    try:
        kwargs: Dict[str, Any] = {
            "model": eval_model,
            "max_iterations": max_iterations,
            "on_evaluation": eval_callback,
        }

        middleware_instance = RubricMiddleware(**kwargs)
        logger.info(f"RubricMiddleware initialized successfully (max_iterations={max_iterations}).")
        return middleware_instance
    except Exception as e:
        logger.error(f"Failed to instantiate RubricMiddleware: {e}")
        return None
