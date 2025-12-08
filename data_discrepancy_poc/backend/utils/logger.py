"""
Logging utility for the Data Discrepancy Detection application.
Provides structured logging with file and console output.
"""

import logging
import sys
from datetime import datetime
from pathlib import Path


def setup_logger(
    name: str = "discrepancy_detector",
    log_level: int = logging.INFO,
    log_to_file: bool = True,
    log_dir: str = "logs"
) -> logging.Logger:
    """
    Setup and configure a logger instance.
    
    Args:
        name: Logger name
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_to_file: Whether to write logs to file
        log_dir: Directory for log files
    
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    
    if logger.handlers:
        return logger
    
    logger.setLevel(log_level)
    
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(funcName)s:%(lineno)d | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    if log_to_file:
        log_path = Path(log_dir)
        log_path.mkdir(parents=True, exist_ok=True)
        
        log_filename = log_path / f"discrepancy_{datetime.now().strftime('%Y%m%d')}.log"
        file_handler = logging.FileHandler(log_filename, encoding="utf-8")
        file_handler.setLevel(log_level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    return logger


logger = setup_logger()


def log_discrepancy_created(study: str, field: str, score: float, rule_flags: str):
    """Log when a new discrepancy is detected and created."""
    logger.info(
        f"DISCREPANCY_CREATED | study={study} | field={field} | "
        f"score={score:.4f} | flags={rule_flags}"
    )


def log_discrepancy_resolved(discrepancy_id: int, action: str, user_id: str):
    """Log when a discrepancy is resolved by a user."""
    logger.info(
        f"DISCREPANCY_RESOLVED | id={discrepancy_id} | action={action} | user={user_id}"
    )


def log_ingestion(source_system: str, record_count: int):
    """Log data ingestion events."""
    logger.info(f"DATA_INGESTED | source={source_system} | records={record_count}")


def log_worker_poll(processed_count: int, pending_count: int):
    """Log worker polling activity."""
    logger.debug(f"WORKER_POLL | processed={processed_count} | pending={pending_count}")


def log_model_prediction(study: str, field: str, score: float, is_discrepancy: bool):
    """Log ML model predictions."""
    logger.debug(
        f"ML_PREDICTION | study={study} | field={field} | "
        f"score={score:.4f} | discrepancy={is_discrepancy}"
    )


def log_error(component: str, error: Exception, context: str = ""):
    """Log errors with context."""
    logger.error(f"ERROR | component={component} | context={context} | error={str(error)}")
