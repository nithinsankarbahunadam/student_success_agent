"""
Observability module for logging, tracing, and metrics.

This module provides:
    - Logger: Structured logging
    - Tracer: Request tracing with agent/tool call tracking
    - Metrics: Basic metrics collection (counters, averages)
"""

from .logger import setup_logger, get_logger
from .tracer import Tracer
from .metrics import Metrics

__all__ = [
    "setup_logger",
    "get_logger",
    "Tracer",
    "Metrics",
]

