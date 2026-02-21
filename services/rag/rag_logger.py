"""
RAG Logger - Centralized observability for RAG pipeline.
Logs all prompts, responses, SQL queries, and performance metrics.
"""

import json
import logging
import time
from datetime import datetime
from typing import Any, Dict, Optional
from pathlib import Path
from functools import wraps


# Create logs directory
LOG_DIR = Path(__file__).parent.parent.parent / "logs" / "rag"
LOG_DIR.mkdir(parents=True, exist_ok=True)

# Configure structured logger
class StructuredFormatter(logging.Formatter):
    def format(self, record):
        log_data = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "component": record.name,
            "message": record.getMessage(),
        }
        # Add extra fields if present
        if hasattr(record, 'extra_data'):
            log_data.update(record.extra_data)
        return json.dumps(log_data)


# Setup loggers
def setup_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(f"rag.{name}")
    logger.setLevel(logging.INFO)
    
    # File handler - JSON structured
    file_handler = logging.FileHandler(LOG_DIR / f"{name}.jsonl")
    file_handler.setFormatter(StructuredFormatter())
    
    # Console handler - human readable
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter(
        '%(asctime)s [%(name)s] %(levelname)s: %(message)s'
    ))
    
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger


# Pre-configured loggers
sql_logger = setup_logger("text_to_sql")
router_logger = setup_logger("router")
synth_logger = setup_logger("synthesizer")


class RAGMetrics:
    """Track performance metrics for RAG pipeline."""
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.metrics = {
                "sql_generations": 0,
                "sql_successes": 0,
                "sql_failures": 0,
                "sql_rejections": 0,  # Security rejections
                "avg_sql_latency_ms": 0,
                "router_calls": 0,
                "synth_calls": 0,
            }
            cls._instance._latencies = []
        return cls._instance
    
    def log_sql_generation(self, success: bool, rejected: bool = False, latency_ms: float = 0):
        self.metrics["sql_generations"] += 1
        if rejected:
            self.metrics["sql_rejections"] += 1
        elif success:
            self.metrics["sql_successes"] += 1
        else:
            self.metrics["sql_failures"] += 1
        
        if latency_ms > 0:
            self._latencies.append(latency_ms)
            self.metrics["avg_sql_latency_ms"] = sum(self._latencies) / len(self._latencies)
    
    def get_metrics(self) -> Dict[str, Any]:
        return self.metrics.copy()


# Singleton instance
rag_metrics = RAGMetrics()


def log_llm_call(logger: logging.Logger):
    """Decorator to log LLM calls with timing and content."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start = time.time()
            
            # Log input
            log_entry = logging.LogRecord(
                name=logger.name,
                level=logging.INFO,
                pathname="",
                lineno=0,
                msg=f"LLM call started: {func.__name__}",
                args=(),
                exc_info=None
            )
            log_entry.extra_data = {
                "function": func.__name__,
                "event": "llm_call_start",
                "input_preview": str(args[0])[:200] if args else str(kwargs)[:200]
            }
            logger.handle(log_entry)
            
            try:
                result = func(*args, **kwargs)
                latency_ms = (time.time() - start) * 1000
                
                # Log success
                log_entry = logging.LogRecord(
                    name=logger.name,
                    level=logging.INFO,
                    pathname="",
                    lineno=0,
                    msg=f"LLM call completed: {func.__name__}",
                    args=(),
                    exc_info=None
                )
                log_entry.extra_data = {
                    "function": func.__name__,
                    "event": "llm_call_success",
                    "latency_ms": round(latency_ms, 2),
                    "output_preview": str(result)[:300] if result else "None"
                }
                logger.handle(log_entry)
                
                return result
                
            except Exception as e:
                latency_ms = (time.time() - start) * 1000
                
                # Log failure
                log_entry = logging.LogRecord(
                    name=logger.name,
                    level=logging.ERROR,
                    pathname="",
                    lineno=0,
                    msg=f"LLM call failed: {func.__name__}",
                    args=(),
                    exc_info=None
                )
                log_entry.extra_data = {
                    "function": func.__name__,
                    "event": "llm_call_error",
                    "latency_ms": round(latency_ms, 2),
                    "error": str(e)
                }
                logger.handle(log_entry)
                raise
        
        return wrapper
    return decorator


def log_sql_execution(sql: str, success: bool, row_count: int = 0, error: str = None):
    """Log SQL query execution."""
    log_entry = logging.LogRecord(
        name=sql_logger.name,
        level=logging.INFO if success else logging.ERROR,
        pathname="",
        lineno=0,
        msg="SQL execution",
        args=(),
        exc_info=None
    )
    log_entry.extra_data = {
        "event": "sql_execution",
        "sql": sql[:500],  # Truncate long queries
        "success": success,
        "row_count": row_count,
        "error": error
    }
    sql_logger.handle(log_entry)


def log_security_rejection(reason: str, user_query: str, generated_sql: str = None):
    """Log security rejections for audit trail."""
    log_entry = logging.LogRecord(
        name=sql_logger.name,
        level=logging.WARNING,
        pathname="",
        lineno=0,
        msg=f"SQL REJECTED: {reason}",
        args=(),
        exc_info=None
    )
    log_entry.extra_data = {
        "event": "security_rejection",
        "reason": reason,
        "user_query": user_query[:200],
        "generated_sql": generated_sql[:300] if generated_sql else None
    }
    sql_logger.handle(log_entry)
    rag_metrics.log_sql_generation(success=False, rejected=True)
