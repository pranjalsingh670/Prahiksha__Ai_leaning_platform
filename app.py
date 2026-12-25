"""
app.py - Prashiksha Flask application
Run: flask --app app run --debug
"""
from __future__ import annotations

import os
import sys
import uuid
from datetime import datetime
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, session, url_for

sys.path.insert(0, os.path.dirname(__file__))

from backend.agent import AITutorAgent
from backend.session_manager import SessionManager
from backend.translator import SUPPORTED_LANGUAGES, TranslationModule

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", os.getenv("SECRET_KEY", "prashiksha-dev-secret"))
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["PERMANENT_SESSION_LIFETIME"] = 86400 * 7

@app.before_request
def make_session_permanent():
    session.permanent = True

@app.after_request
def add_header(response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

LEARNING_STATES: dict[str, dict] = {}


LEARNING_TYPES = {
    "explanation": {
        "icon": "lightbulb",
        "label": "Deep Explanation",
        "desc": "Comprehensive, layered teaching with examples, analogies, and subtopics.",
    },
    "qa": {
        "icon": "messages-square",
        "label": "Q&A Mode",
        "desc": "High-yield Questions & Answers pairs covering essential concepts.",
    },
    "roadmap": {
        "icon": "map",
        "label": "Roadmap Journey",
        "desc": "Visual step-by-step map: bite-sized topic portion -> flashcards -> next topic.",
    },
    "summary": {
        "icon": "clipboard-list",
        "label": "Quick Summary",
        "desc": "Definitions, key takeaways, glossary terms, and mental model.",
    },
    "practice": {
        "icon": "pencil-ruler",
        "label": "Practice Problems",
        "desc": "Progressive exercises with hints and solution strategies.",
    },
}

QUICK_TOPICS = ["Machine Learning", "Photosynthesis", "World War II", "Python Basics", "Trigonometry"]


def _initial_learning_state() -> dict:
    return {
        "user": None,
        "session_id": None,
        "topic": None,
        "response_type": None,
        "chat_history": [],
        "language": "en",
        "understanding_level": 0.5,
        "section_content": "",
        "current_flashcards": [],
        "current_card_idx": 0,
        "quiz_answers": [],
        "roadmap_data": None,
        "current_roadmap_step": None,
        "completed_milestones": [],
        "prev_session_id": None,
        "notes": [],
        "past_topics": [],
    }


def _record_topic_progress(state: dict, topic: str, mastery: float = None):
    if not topic or not str(topic).strip():
        return
    topic_clean = str(topic).strip()
    past = state.setdefault("past_topics", [])
    entry = next((item for item in past if item.get("topic", "").strip().lower() == topic_clean.lower()), None)
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M")
    if entry:
        if mastery is not None:
            entry["mastery_score"] = round(mastery, 2)
        entry["sessions_count"] = entry.get("sessions_count", 1) + 1
        entry["last_visited"] = now_str
        past.remove(entry)
        past.insert(0, entry)
    else:
        past.insert(0, {
            "topic": topic_clean,
            "mastery_score": round(mastery if mastery is not None else state.get("understanding_level", 0.5), 2),
            "sessions_count": 1,
            "last_visited": now_str,
        })


def _state() -> dict:
    state_id = session.get("learning_state_id")
    if not state_id:
        state_id = uuid.uuid4().hex
        session["learning_state_id"] = state_id
    if state_id not in LEARNING_STATES:
        legacy_state = session.pop("learning_state", None)
        st = legacy_state or _initial_learning_state()
        if session.get("user_data"):
            st["user"] = session.get("user_data")
        if session.get("current_topic"):
            st["topic"] = session.get("current_topic")
        if session.get("current_response_type"):
            st["response_type"] = session.get("current_response_type")
        if session.get("current_session_id"):
            st["session_id"] = session.get("current_session_id")
        LEARNING_STATES[state_id] = st
        session.modified = True
    else:
        st = LEARNING_STATES[state_id]
        if not st.get("user") and session.get("user_data"):
            st["user"] = session.get("user_data")
        if not st.get("topic") and session.get("current_topic"):
            st["topic"] = session.get("current_topic")
        if not st.get("response_type") and session.get("current_response_type"):
            st["response_type"] = session.get("current_response_type")
        if not st.get("session_id") and session.get("current_session_id"):
            st["session_id"] = session.get("current_session_id")
    return LEARNING_STATES[state_id]


def _save_state(state: dict):
    state_id = session.get("learning_state_id")
    if not state_id:
        state_id = uuid.uuid4().hex
        session["learning_state_id"] = state_id
    LEARNING_STATES[state_id] = state
    if state.get("user"):
        session["user_data"] = state["user"]
    if state.get("topic"):
        session["current_topic"] = state["topic"]
    elif "current_topic" in session and state.get("topic") is None:
        session.pop("current_topic", None)
    if state.get("response_type"):
        session["current_response_type"] = state["response_type"]
    elif "current_response_type" in session and state.get("response_type") is None:
        session.pop("current_response_type", None)
    if state.get("session_id"):
        session["current_session_id"] = state["session_id"]
    session.modified = True


def _reset_state(state: dict | None = None):
    state_id = uuid.uuid4().hex
    session["learning_state_id"] = state_id
    new_st = state or _initial_learning_state()
    LEARNING_STATES[state_id] = new_st
    if new_st.get("user"):
        session["user_data"] = new_st["user"]
    if new_st.get("topic"):
        session["current_topic"] = new_st["topic"]
    if new_st.get("response_type"):
        session["current_response_type"] = new_st["response_type"]
    if new_st.get("session_id"):
        session["current_session_id"] = new_st["session_id"]
    session.modified = True


_DB_AVAILABLE: bool | None = None


def _get_sm() -> SessionManager | None:
    global _DB_AVAILABLE
    if _DB_AVAILABLE is False:
        return None
    try:
        sm = SessionManager()
        if _DB_AVAILABLE is None:
            from sqlalchemy import text
            sm.db.execute(text("SELECT 1"))
            _DB_AVAILABLE = True
        return sm
    except Exception:
        _DB_AVAILABLE = False
        return None


def _get_agent(state: dict) -> AITutorAgent:
    return AITutorAgent(
        understanding_level=state.get("understanding_level", 0.5),
        language=state.get("language", "en"),
    )


def _get_translator() -> TranslationModule:
    return TranslationModule()


def _add_message(state: dict, role: str, content: str):
    state.setdefault("chat_history", []).append({"role": role, "content": content})
    sm = _get_sm()
    if sm and state.get("session_id") and role in {"user", "assistant", "system"}:
        try:
            sm.save_message(state["session_id"], role, content, state.get("language", "en"))
        except Exception:
            pass
        finally:
            sm.close()


def _build_local_journey_data(state: dict) -> dict:
    answers = state.get("quiz_answers", [])
    history = state.get("chat_history", [])
    total = max(len(answers), 1)
    return {
        "topic": state.get("topic") or "General",
        "session_duration_minutes": 0,
        "messages_exchanged": sum(1 for msg in history if msg.get("role") in ("user", "assistant")),
        "quiz_results": {
            "total_questions": len(answers),
            "correct_answers": sum(1 for ans in answers if ans.get("is_correct")),
            "average_score": sum(ans.get("score", 0) for ans in answers) / total,
            "accuracy_percent": round(sum(ans.get("score", 0) for ans in answers) / total * 100, 1),
        },
        "understanding_level": state.get("understanding_level", 0.5),
        "weak_topics": [],
        "roadmap_progress": {"total_steps": 0, "completed_steps": 0, "completed_titles": []},
        "overall_progress": [],
        "quiz_attempts": [
            {
                "question": (ans.get("card") or {}).get("question", "Question"),
                "user_answer": ans.get("user_answer", ""),
                "correct_answer": (ans.get("card") or {}).get("answer", ""),
                "is_correct": ans.get("is_correct", False),
                "score": ans.get("score", 0.0),
            }
            for ans in answers
        ],
    }


def _fallback_lesson(topic: str, response_type: str) -> str:
    if response_type == "qa":
        return (
            f"### 🎯 Essential Questions & Answers for {topic}\n\n"
            f"#### ❓ Q1: What is the fundamental premise and purpose of {topic}?\n"
            f"**Answer:** {topic} establishes a systematic framework to analyze, model, and solve core problems using structured principles.\n"
            f"**Key Concept:** Core definition & objective\n\n"
            f"#### ❓ Q2: How does {topic} operate in practice?\n"
            f"**Answer:** It applies clear mechanisms and rule sets that transform input requirements into verified, dependable outcomes.\n"
            f"**Key Concept:** Execution pipeline & mechanisms\n\n"
            f"#### ❓ Q3: What is a classic real-world application of {topic}?\n"
            f"**Answer:** It powers modern technology, scientific analysis, and engineering solutions to automate decisions and eliminate guesswork.\n"
            f"**Key Concept:** Practical utility\n\n"
            f"#### ❓ Q4: What common mistake do learners make when studying {topic}?\n"
            f"**Answer:** Trying to memorize advanced syntax or variations without understanding the fundamental reasoning first.\n"
            f"**Key Concept:** Pitfall avoidance\n\n"
            f"💡 *Ask any specific question in the box below to get an instant dedicated concept breakdown!*"
        )
    if response_type == "summary":
        return (
            f"### ⚡ Quick Summary: {topic}\n\n"
            f"**Definition:** {topic} is a vital discipline focusing on structured principles, practical mechanisms, and verified real-world applications.\n\n"
            f"**Key Takeaways:**\n"
            f"- Understand foundational definitions and vocabulary.\n"
            f"- Master the sequential mechanisms that govern how it works.\n"
            f"- Connect abstract concepts to practical problem-solving.\n"
            f"- Watch out for common edge-case assumptions.\n"
            f"- Periodic flashcard self-testing cements retention.\n\n"
            f"**Essential Terms:**\n"
            f"- **Foundations:** The root axioms and concepts of {topic}.\n"
            f"- **Mechanisms:** The workflow through which outcomes are generated.\n"
            f"- **Application:** Hands-on scenarios where {topic} provides value.\n\n"
            f"**Analogy:** Treat {topic} like a master recipe—combine the core ingredients in correct order, and the outcome is consistently great."
        )
    if response_type == "practice":
        return (
            f"### 🏋️ Practice Problems for {topic}\n\n"
            f"#### Problem 1: Conceptual Warm-up\n"
            f"Define the primary mechanism of {topic} in your own words, and identify one real situation where it is essential.\n"
            f"*Hint: Think about the main problem it solves.*\n\n"
            f"#### Problem 2: Applied Scenario\n"
            f"If an implementation of {topic} produces inconsistent results, what diagnostic step would you take first?\n"
            f"*Hint: Review input states and core constraints.*\n\n"
            f"#### Problem 3: Optimization Challenge\n"
            f"How would you improve the efficiency and accuracy of a workflow based on {topic}?\n"
            f"*Hint: Identify bottlenecks and redundant calculations.*\n\n"
            f"👉 **Type your answers or questions below to practice!**"
        )
    if response_type == "roadmap":
        return (
            f"### 🗺️ Learning Roadmap: {topic}\n\n"
            f"Welcome to your structured learning path for **{topic}**!\n\n"
            f"👉 **Click on any topic or milestone card above** to start studying that concept. You can use the left (`◀`) and right (`▶`) arrows to browse all milestones and jump directly to whichever topic you wish to learn."
        )
    return (
        f"### 💡 Deep Explanation: {topic}\n\n"
        f"Welcome to Prashiksha's in-depth masterclass on **{topic}**.\n\n"
        f"1. **Core Concept:** {topic} is built on fundamental principles that govern how problems are structured and solved.\n"
        f"2. **How It Works:** By breaking down the problem into logical layers, each step builds on verified principles.\n"
        f"3. **Practical Example:** In industry and research, applying {topic} reduces complexity and ensures reliable results.\n"
        f"4. **Common Pitfalls:** Watch out for assumptions about edge cases and skipping intermediate steps.\n\n"
        f"Ready to explore deeper? Ask any follow-up question below or test yourself with flashcards!"
    )


def _ai_error_text(error: Exception) -> str:
    if os.getenv("PRASHIKSHA_DEBUG_AI", "").lower() in {"1", "true", "yes"}:
        return f"\n\nAI debug: {type(error).__name__}: {error}"
    return ""


def _fallback_cards(topic: str) -> list[dict]:
    return [
        {
            "type": "mcq",
            "is_multiple": False,
            "question": f"What is the primary foundation of {topic}?",
            "options": [
                f"A) The fundamental principles and concepts that govern {topic}",
                f"B) An unrelated topic with no connection to {topic}",
                f"C) A historical misconception completely discarded today",
                f"D) Arbitrary rules with no systematic application",
            ],
            "answer": "A",
            "explanation": f"Option A accurately highlights the foundational principles that define {topic}.",
            "topic": topic,
        },
        {
            "type": "multiple",
            "is_multiple": True,
            "question": f"Which of the following are primary benefits of studying {topic}? (Select all that apply)",
            "options": [
                f"A) Developing structured problem-solving skills in {topic}",
                f"B) Memorizing arbitrary terms without conceptual understanding",
                f"C) Applying verified methodologies to real-world scenarios",
                f"D) Completely ignoring experimental and analytical data",
            ],
            "answer": ["A", "C"],
            "explanation": f"Options A and C are core benefits of mastering {topic}, whereas memorizing without comprehension or ignoring data are bad practices.",
            "topic": topic,
        },
        {
            "type": "mcq",
            "is_multiple": False,
            "question": f"Which of the following best represents a practical application of {topic}?",
            "options": [
                f"A) Applying its core techniques to solve real-world problems",
                f"B) Memorizing terms without understanding their use",
                f"C) Ignoring all experimental and analytical data",
                f"D) Using completely arbitrary rules without validation",
            ],
            "answer": "A",
            "explanation": f"Applying principles to solve practical challenges is the primary application of {topic}.",
            "topic": topic,
        },
    ]
