"""
Memory management for the Student Success CoPilot system.

This module provides:
    - MemoryBank: Long-term memory storage (student profiles, summaries)
    - SessionManager: Session lifecycle and conversation history
    - ContextCompaction: Context summarization and compaction
"""

from .memory_bank import MemoryBank
from .session_manager import SessionManager
from .context_compaction import ContextCompaction

__all__ = [
    "MemoryBank",
    "SessionManager",
    "ContextCompaction",
]

