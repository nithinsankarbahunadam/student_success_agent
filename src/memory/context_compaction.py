"""
Context Compaction - Summarizes and compacts conversation history.

This module provides functionality to reduce context size by summarizing
older messages while preserving important information.
"""

from typing import Dict, Any, List, Optional

from ..observability.logger import get_logger

logger = get_logger(__name__)


class ContextCompaction:
    """
    Handles context compaction for conversation history.
    
    When conversation history grows too large, this class:
    - Summarizes older messages
    - Keeps recent messages verbatim
    - Preserves important decisions and constraints
    """
    
    def __init__(
        self,
        max_tokens: int = 8000,
        compaction_threshold: int = 6000,
        keep_recent_messages: int = 10,
    ) -> None:
        """
        Initialize the ContextCompaction.
        
        Args:
            max_tokens: Maximum tokens before compaction is triggered
            compaction_threshold: Token threshold to start compaction
            keep_recent_messages: Number of recent messages to keep verbatim
        """
        self.max_tokens = max_tokens
        self.compaction_threshold = compaction_threshold
        self.keep_recent_messages = keep_recent_messages
        
        logger.info(
            f"ContextCompaction initialized: "
            f"max_tokens={max_tokens}, threshold={compaction_threshold}"
        )
    
    def estimate_tokens(self, text: str) -> int:
        """
        Estimate token count for text (rough approximation).
        
        Args:
            text: Text to estimate
            
        Returns:
            Estimated token count (characters / 4 as approximation)
        """
        # Rough approximation: 1 token ≈ 4 characters
        return len(text) // 4
    
    def should_compact(self, messages: List[Dict[str, Any]]) -> bool:
        """
        Check if conversation history should be compacted.
        
        Args:
            messages: List of message dictionaries
            
        Returns:
            True if compaction is needed
        """
        total_tokens = sum(
            self.estimate_tokens(msg.get("content", ""))
            for msg in messages
        )
        
        return total_tokens > self.compaction_threshold
    
    def compact_messages(
        self,
        messages: List[Dict[str, Any]],
        session_context: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Compact conversation history by summarizing older messages.
        
        Args:
            messages: List of message dictionaries
            session_context: Optional session context for better summarization
            
        Returns:
            Compacted list of messages with summary inserted
        """
        if not self.should_compact(messages):
            return messages
        
        logger.info(f"Compacting {len(messages)} messages")
        
        # Keep recent messages verbatim
        recent_messages = messages[-self.keep_recent_messages:]
        old_messages = messages[:-self.keep_recent_messages]
        
        # Create summary of older messages
        summary = self._create_summary(old_messages, session_context)
        
        # Return summary message + recent messages
        compacted = [
            {
                "role": "system",
                "content": summary,
                "metadata": {
                    "type": "compacted_summary",
                    "original_message_count": len(old_messages),
                },
            }
        ] + recent_messages
        
        logger.info(f"Compacted to {len(compacted)} messages")
        return compacted
    
    def _create_summary(
        self,
        messages: List[Dict[str, Any]],
        session_context: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Create a summary of older messages.
        
        Args:
            messages: Messages to summarize
            session_context: Optional session context
            
        Returns:
            Summary string
        """
        # TODO: Use ADK agent to create intelligent summary that preserves
        # important context, decisions, and constraints
        # For now, create a simple text summary
        
        user_messages = [m for m in messages if m.get("role") == "user"]
        assistant_messages = [m for m in messages if m.get("role") == "assistant"]
        
        summary_parts = [
            f"Previous conversation summary ({len(messages)} messages):",
            f"- {len(user_messages)} user messages",
            f"- {len(assistant_messages)} assistant responses",
        ]
        
        # Extract key information from messages
        key_info = []
        for msg in messages:
            content = msg.get("content", "")
            metadata = msg.get("metadata", {})
            
            # Look for important decisions or constraints
            if metadata.get("type") == "plan_created":
                key_info.append(f"Plan created: {metadata.get('plan_id', 'N/A')}")
            elif metadata.get("type") == "task_created":
                key_info.append(f"Task created: {metadata.get('task_id', 'N/A')}")
        
        if key_info:
            summary_parts.append("\nKey decisions:")
            summary_parts.extend(f"- {info}" for info in key_info)
        
        return "\n".join(summary_parts)

