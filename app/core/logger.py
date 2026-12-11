# app/core/logger.py

import os
import logging
import sys
from logging.handlers import RotatingFileHandler
from app.core.config import settings


def setup_logger():
    """
    Configures centralized logging system.
    Outputs to:
    1. Console (sys.stdout)
    2. logs/agent.log (comprehensive log of LLM, tools, subagents, middleware, and API queries)
    3. logs/error.log (filtered for errors and exceptions only)
    """
    # 📁 Ensure log directory exists
    log_dir = settings.LOG_DIR
    if not os.path.exists(log_dir):
        os.makedirs(log_dir, exist_ok=True)

    # 🛠️ Define clear, timestamped log format
    log_format = logging.Formatter(
        "%(asctime)s - [%(name)s] - %(levelname)s - %(message)s"
    )

    # 🔗 Root Logger Configuration
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))

    # 🧹 Clear existing handlers to prevent duplicate lines
    if root_logger.hasHandlers():
        root_logger.handlers.clear()

    # 🖥️ Console Handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(log_format)
    root_logger.addHandler(console_handler)

    # 🤖 Dedicated Agent Log File Handler (logs/agent.log)
    agent_log_path = os.path.join(log_dir, "agent.log")
    agent_handler = RotatingFileHandler(
        agent_log_path,
        maxBytes=settings.LOG_MAX_BYTES,
        backupCount=settings.LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    agent_handler.setFormatter(log_format)
    agent_handler.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
    root_logger.addHandler(agent_handler)

    # 🚨 Error Logs File Handler (logs/error.log)
    error_log_path = os.path.join(log_dir, "error.log")
    error_handler = RotatingFileHandler(
        error_log_path,
        maxBytes=settings.LOG_MAX_BYTES,
        backupCount=settings.LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(log_format)
    root_logger.addHandler(error_handler)

    root_logger.info(f"📝 Logging initialized: agent logs writing to '{agent_log_path}'")
    return root_logger


def get_logger(name: str):
    """Utility function to retrieve a named logger."""
    return logging.getLogger(name)
