"""
Session Manager - Manages session lifecycle and conversation history.

This module handles:
- Session creation and retrieval
- Conversation history within sessions
- Session expiration
- Context retrieval for agents
"""

from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from pathlib import Path
import json

from ..observability.logger import get_logger

logger = get_logger(__name__)


class SessionManager:
    """
    Manages sessions and conversation history.
    
    Sessions are identified by: {student_id}_{term}_{week_number}
    Each session maintains:
    - Conversation history (messages)
    - Session metadata
    - Current context
    """
    
    def __init__(
        self,
        storage_dir: Optional[str] = None,
        expiry_hours: int = 168,  # 1 week default
    ) -> None:
        """
        Initialize the SessionManager.
        
        Args:
            storage_dir: Directory for storing session data (default: data/sessions)
            expiry_hours: Session expiry time in hours
        """
        self.storage_dir = Path(storage_dir or "data/sessions")
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.expiry_hours = expiry_hours
        
        # In-memory session cache
        self.sessions: Dict[str, Dict[str, Any]] = {}
        
        logger.info(f"SessionManager initialized with storage: {self.storage_dir}")
    
    def create_session(
        self,
        student_id: str,
        term: str,
        week_number: int,
        initial_context: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Create a new session.
        
        Args:
            student_id: Student identifier
            term: Term/semester identifier
            week_number: Week number
            initial_context: Optional initial context dictionary
            
        Returns:
            Session ID string
        """
        session_id = f"{student_id}_{term}_{week_number}"
        
        session = {
            "session_id": session_id,
            "student_id": student_id,
            "term": term,
            "week_number": week_number,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "messages": [],
            "context": initial_context or {},
        }
        
        self.sessions[session_id] = session
        logger.info(
            "Session created",
            session_id=session_id,
            student_id=student_id,
            term=term,
            week_number=week_number,
        )
        
        return session_id
    
    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a session by ID.
        
        Args:
            session_id: Session identifier
            
        Returns:
            Session dictionary or None if not found or expired
        """
        # Check in-memory cache first
        if session_id in self.sessions:
            session = self.sessions[session_id]
            if self._is_session_expired(session):
                del self.sessions[session_id]
                return None
            return session
        
        # Try loading from disk
        session_path = self.storage_dir / f"{session_id}.json"
        if session_path.exists():
            try:
                with open(session_path, "r") as f:
                    session = json.load(f)
                if self._is_session_expired(session):
                    return None
                self.sessions[session_id] = session
                return session
            except Exception as e:
                logger.error(
                    "Error loading session",
                    session_id=session_id,
                    error=str(e),
                    session_path=str(session_path),
                    exc_info=True,
                )
        
        return None
    
    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        Add a message to the session conversation history.
        
        Args:
            session_id: Session identifier
            role: Message role (user, assistant, system)
            content: Message content
            metadata: Optional metadata dictionary
            
        Returns:
            True if added successfully
        """
        session = self.get_session(session_id)
        if not session:
            logger.warning("Session not found", session_id=session_id, role=role)
            return False
        
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {},
        }
        
        session["messages"].append(message)
        session["updated_at"] = datetime.now().isoformat()
        
        logger.debug(f"Message added to session: {session_id}")
        return True
    
    def get_conversation_history(
        self,
        session_id: str,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get conversation history for a session.
        
        Args:
            session_id: Session identifier
            limit: Optional limit on number of messages to return
            
        Returns:
            List of message dictionaries
        """
        session = self.get_session(session_id)
        if not session:
            return []
        
        messages = session.get("messages", [])
        if limit:
            messages = messages[-limit:]
        
        return messages
    
    def update_context(
        self,
        session_id: str,
        context_updates: Dict[str, Any],
    ) -> bool:
        """
        Update session context.
        
        Args:
            session_id: Session identifier
            context_updates: Dictionary with context updates
            
        Returns:
            True if updated successfully
        """
        session = self.get_session(session_id)
        if not session:
            return False
        
        session["context"].update(context_updates)
        session["updated_at"] = datetime.now().isoformat()
        
        return True
    
    def save_session(self, session_id: str) -> bool:
        """
        Persist a session to disk.
        
        Args:
            session_id: Session identifier
            
        Returns:
            True if saved successfully
        """
        session = self.sessions.get(session_id)
        if not session:
            return False
        
        session_path = self.storage_dir / f"{session_id}.json"
        
        try:
            with open(session_path, "w") as f:
                json.dump(session, f, indent=2)
            return True
        except Exception as e:
            logger.error(
                "Error saving session",
                session_id=session_id,
                error=str(e),
                session_path=str(session_path),
                exc_info=True,
            )
            return False
    
    def _is_session_expired(self, session: Dict[str, Any]) -> bool:
        """
        Check if a session has expired based on last update time.
        
        Args:
            session: Session dictionary with updated_at or created_at timestamp
            
        Returns:
            True if session has expired, False otherwise
        """
        updated_at = datetime.fromisoformat(session.get("updated_at", session.get("created_at")))
        expiry_time = updated_at + timedelta(hours=self.expiry_hours)
        return datetime.now() > expiry_time

