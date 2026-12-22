"""
backend/session_manager.py - Session lifecycle management
Handles: creating/resuming sessions, saving messages, tracking progress
"""
from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session as DBSession

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from database.db import (
    User, Session, Message, QuizAttempt, UserProgress, RoadmapStep, get_db_session
)


class SessionManager:
    def __init__(self):
        self.db: DBSession = get_db_session()

    # ─── User ─────────────────────────────────────────────────────────────────

    def get_or_create_user(self, name: str, email: str, language: str = "en") -> User:
        user = self.db.query(User).filter_by(email=email).first()
        if not user:
            user = User(name=name, email=email, language_pref=language)
            self.db.add(user)
            self.db.commit()
            self.db.refresh(user)
        else:
            user.last_login = datetime.utcnow()
            if language != "en":
                user.language_pref = language
            self.db.commit()
        return user

    def update_language(self, user_id: int, language: str):
        user = self.db.query(User).get(user_id)
        if user:
            user.language_pref = language
            self.db.commit()

    # ─── Session ──────────────────────────────────────────────────────────────

    def create_session(self, user_id: int, topic: str, response_type: str) -> Session:
        session = Session(
            user_id=user_id,
            topic=topic,
            response_type=response_type,
            status="active"
        )
        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)
        self._increment_topic_sessions(user_id, topic)
        return session

    def get_active_session(self, user_id: int) -> Optional[Session]:
        return (
            self.db.query(Session)
            .filter_by(user_id=user_id, status="active")
            .order_by(Session.started_at.desc())
            .first()
        )

    def get_last_session_for_topic(self, user_id: int, topic: str) -> Optional[Session]:
        return (
            self.db.query(Session)
            .filter_by(user_id=user_id, topic=topic)
            .filter(Session.status.in_(["paused", "completed"]))
            .order_by(Session.started_at.desc())
            .first()
        )

    def resume_session(self, session_id: int) -> Optional[Session]:
        session = self.db.query(Session).get(session_id)
        if session:
            session.status = "active"
            self.db.commit()
        return session

    def pause_session(self, session_id: int):
        session = self.db.query(Session).get(session_id)
        if session:
            session.status = "paused"
            self.db.commit()

    def end_session(self, session_id: int):
        session = self.db.query(Session).get(session_id)
        if session:
            session.status = "completed"
            session.ended_at = datetime.utcnow()
            self.db.commit()

    def update_understanding(self, session_id: int, level: float, user_id: int = None, topic: str = None):
        session = self.db.query(Session).get(session_id)
        if session:
            session.understanding_level = level
            self.db.commit()
        if user_id and topic:
            self._update_mastery(user_id, topic, level)

    # ─── Messages ─────────────────────────────────────────────────────────────

    def save_message(self, session_id: int, role: str, content: str, language: str = "en") -> Message:
        msg = Message(
            session_id=session_id,
            role=role,
            content=content,
            language=language
        )
        self.db.add(msg)
        self.db.commit()
        self.db.refresh(msg)
        return msg

    def get_history(self, session_id: int, limit: int = 20) -> list[dict]:
        messages = (
            self.db.query(Message)
            .filter_by(session_id=session_id)
            .filter(Message.role.in_(["user", "assistant"]))
            .order_by(Message.timestamp.desc())
            .limit(limit)
            .all()
        )
        return [
            {"role": m.role, "content": m.content, "timestamp": str(m.timestamp)}
            for m in reversed(messages)
        ]

    # ─── Quiz / Flashcards ────────────────────────────────────────────────────
