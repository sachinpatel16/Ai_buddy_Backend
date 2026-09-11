# app/core/logger.py

import os
import logging
import sys
from logging.handlers import RotatingFileHandler
from app.core.config import settings


def setup_logger():
    """
    Configure a centralized logging system with rotating file handlers.
    Outputs to console, logs.log (all), and error.log (errors only).
    """
    # 📁 Ensure log directory exists
    log_dir = settings.LOG_DIR
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)

    # 🛠️ Define format
    log_format = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # 🔗 Get root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(settings.LOG_LEVEL)

    # 🧹 Clear existing handlers (if any)
    if root_logger.hasHandlers():
        root_logger.handlers.clear()

    # 🖥️ Console Handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(log_format)
    root_logger.addHandler(console_handler)

    # 🖊️ General Logs File Handler (INFO and above)
    general_log_path = os.path.join(log_dir, "logs.log")
    general_handler = RotatingFileHandler(
        general_log_path,
        maxBytes=settings.LOG_MAX_BYTES,
        backupCount=settings.LOG_BACKUP_COUNT,
        encoding="utf-8"
    )
    general_handler.setFormatter(log_format)
    root_logger.addHandler(general_handler)

    # 🚨 Error Logs File Handler (ERROR and above)
    error_log_path = os.path.join(log_dir, "error.log")
    error_handler = RotatingFileHandler(
        error_log_path,
        maxBytes=settings.LOG_MAX_BYTES,
        backupCount=settings.LOG_BACKUP_COUNT,
        encoding="utf-8"
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(log_format)
    root_logger.addHandler(error_handler)

    return root_logger


def get_logger(name: str):
    """
    Utility function to get a named logger.
    """
    return logging.getLogger(name)


# ✅ Initialize logger when this module is imported (optional, but convenient)
# logger = setup_logger()
# This is usually done once in main.py
