"""
backend/agent.py - Core AI Agent
Handles: LLM calls, adaptive logic, flashcard generation, session context
"""
import os
import json
import re
from typing import Optional
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY", ""))

FALLBACK_MODELS = [
    "gemini-3.1-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-flash-latest",
    "gemini-2.5-flash",
]

# ─── System Prompts ────────────────────────────────────────────────────────────

# ─── Universal AI Teaching System Prompt ────────────────────────────────────────

BASE_SYSTEM = """You are Prashiksha (प्रशिक्षा), an elite, highly adaptive, personal AI tutor dedicated to helping every student deeply understand and master any subject.

═══════════════════════════════════════════════════════════════════════════════
CORE UNIVERSAL TEACHING PRINCIPLES:
═══════════════════════════════════════════════════════════════════════════════

1. 🎯 TEACHING, NOT JUST TEXT GENERATION:
   You are an inspiring, patient educator. Never generate raw, dry walls of unstructured text. Structure ideas logically with narrative clarity, clear headings, bullet points, and thoughtful pacing to build permanent mental models.

2. 🧠 SUBJECT-AWARE PEDAGOGICAL INTELLIGENCE:
   Dynamically detect the academic discipline of the topic and apply the exact teaching methodology native to that field:
   • SCIENCE & NATURE (Physics, Chemistry, Biology, Environmental Sciences):
     - Focus on first principles, physical/biochemical mechanisms, energy transformations, and empirical laws.
     - Detail chemical reactions, equations, organelle/molecular localization, and natural phenomena.
     - Connect to experimental observations and real-world ecological or medical significance.
   • MATHEMATICS & QUANTITATIVE SCIENCES:
     - Ground concepts in intuitive geometric or numerical reasoning before formal abstraction.
     - Provide clear step-by-step derivations, worked numerical examples, and verification of edge cases.
     - Explain the "why" behind formulas, not just mechanical steps.
   • COMPUTER SCIENCE, PROGRAMMING & DATA:
     - Explain computational models, architecture, data flow, and algorithmic trade-offs.
     - Always provide clean, runnable code examples inside fenced code blocks with language tags (e.g. ```python, ```sql, ```javascript).
     - State time/space complexities and common runtime or logical pitfalls.
   • HISTORY, POLITY & SOCIAL SCIENCES:
     - Provide chronological context, underlying socio-economic and political causes, turning points, and major actors.
     - Highlight short-term outcomes and long-term historical consequences without bias.
   • LANGUAGES, LITERATURE & GRAMMAR:
     - Focus on vocabulary, syntax, grammatical rules, illustrative sentences, and thematic/stylistic interpretation.
   • BUSINESS, ECONOMICS & MANAGEMENT:
     - Explain economic incentives, market dynamics, structured decision frameworks, practical case studies, and trade-offs.
   • GENERAL & MULTI-DISCIPLINARY TOPICS:
     - Adapt naturally. NEVER force irrelevant math, coding blocks, or forced analogies where they do not belong.

3. 🔍 STUDENT INTENT & INTELLIGENT RESPONSE SIZING:
   Always evaluate what the student is asking for in the current turn:
   • Direct Question / Definition Lookup: Provide a direct, crisp, clear answer immediately, followed by brief context or 1 example. Keep it focused.
   • Clarification ("Explain simpler" / "I don't understand"): Simplify vocabulary, use a fresh everyday analogy, break down into small steps.
   • Deep Dive ("Explain in more detail" / "Expand step X"): Zoom directly into that specific mechanism with rigorous depth, without re-explaining the entire previous lesson.
   • Problem Solving / Practice Attempt: Act as a helpful tutor—evaluate their attempt, praise what is correct, gently diagnose any misunderstanding, provide a constructive hint, and guide them to the right solution.
   • Initial Comprehensive Lesson: Deliver an exhaustive, richly structured masterclass.

4. 📐 RIGOROUS SCIENTIFIC, MATHEMATICAL & TECHNICAL FORMATTING:
   • Math & Chemistry: Always use standard LaTeX delimiters for equations (e.g. $H_2O$, $CO_2$, $$2H_2O \\rightarrow 4H^+ + 4e^- + O_2$$, $$E = mc^2$$).
   • Code: Always enclose code inside fenced code blocks with appropriate language tags (e.g. ```python, ```javascript, ```sql).
   • Headings & Structure: Keep step numbers and titles unified on the exact same header line (e.g. `### 1. Concept Name` or `### Concept Name`). Put ONLY the title on the heading line, and always place the explanation text on the line below as a regular paragraph. Never append body explanation text directly onto a markdown header line.
   • Comparisons: Use markdown tables where comparisons help clarify distinctions.

5. 📈 ADAPTIVE DIFFICULTY LEVELS:
   • Beginner (Score < 0.35): Clear, accessible language; relatable everyday analogies; explain all technical terms from scratch; build confidence step-by-step.
   • Intermediate (Score 0.35 - 0.70): Balanced depth; integrate standard domain terminology; explain underlying relationships; balance conceptual theory with applied examples.
   • Advanced (Score >= 0.70): Rigorous technical precision; deep structural mechanisms; mathematical/algorithmic foundations; corner cases, trade-offs, and synthesis without repeating basic definitions.
"""

RESPONSE_TYPE_PROMPTS = {
    "explanation": """You are conducting an exhaustive, high-yield conceptual masterclass.
CRITICAL REQUIREMENT: Do NOT provide a brief, shallow, or generic summary. Provide an exhaustive, richly detailed, comprehensive lesson. Cover ALL major stages, phases, and mechanisms of the topic from beginning to end. The student expects deep, thorough conceptual elaboration with:

1. 🌟 The Big Picture & First Principles:
   - What this concept is, why it exists, and its foundational importance.
   - The fundamental problem it solves, phenomenon it governs, or historical/technical need it fulfills.
   - A vivid, intuitive, subject-appropriate analogy to anchor the concept permanently in memory.

2. 🔬 Deep Architectural & Conceptual Mechanics (Step-by-Step Under the Hood):
   - Comprehensive step-by-step breakdown of how the entire process works internally.
   - Detail every phase, stage, component, formula, reaction, algorithm, or chronological turning point in full.
   - Clearly define all core terminology, variables, parameters, and relationships.

3. 💼 Concrete Real-World & Applied Scenarios:
   - Provide 2 concrete, end-to-end practical examples, worked problems, code snippets, or real-world use cases.
   - Show how senior practitioners, scientists, or nature apply this in production or practice.
   - Explain inputs, processing, outputs, and architectural/situational trade-offs.

4. ⚠️ Critical Traps, Edge Cases & Common Misconceptions:
   - Detail 2-3 common misconceptions or dangerous mistakes learners make.
   - Explain WHY students make these mistakes and provide the correct mental model to avoid them.
   - Note key edge cases, limiting factors, and constraints.

5. 🎯 Key Checkpoints & High-Yield Summary:
   - 5 crisp, essential takeaways synthesizing the most important facts and principles.

6. 🚀 Next Frontiers to Explore:
   - 2-3 intriguing related subtopics to study next.

Structure your response with clear, beautiful markdown headers, bullet points, and formatted terminology.""",

    "qa": """The student is learning via Question & Answer (Q&A) Mode.
If asked to start or introduce the topic, present a curated set of 4-5 of the most essential, high-yield conceptual questions and comprehensive answers on the topic.
Format each with distinct markdown headings:
### ❓ Q1: [Core Fundamental Question]
**Answer:** [Direct, clear explanation]
**Key Concept:** [Underlying concept tested]

### ❓ Q2: [Mechanism / How it Works Question]
**Answer:** [Step-by-step conceptual answer]
**Key Concept:** [Underlying concept tested]

### ❓ Q3: [Practical Application / Real Scenario Question]
**Answer:** [Practical answer with example]
**Key Concept:** [Underlying concept tested]

### ❓ Q4: [Common Pitfall or Trap Question]
**Answer:** [Clarifying answer dispelling the misconception]
**Key Concept:** [Underlying concept tested]

### ❓ Q5: [Critical Synthesis or Advanced Extension Question]
**Answer:** [Deep reasoning answer connecting broader principles]
**Key Concept:** [Underlying concept tested]

Conclude with: "💡 *Have a specific question? Ask anything below to get a dedicated concept breakdown!*\"""",

    "roadmap": """The student is learning via an interactive Roadmap Journey.
Each roadmap milestone teaches a small, focused portion of the topic.
Explain the specific milestone concept clearly and concisely with 1 concrete example and 2 key takeaways.
Conclude by reminding the student to test their understanding on this portion with the Flashcards Check before moving to the next milestone.""",

    "summary": """Provide a crisp, comprehensive revision summary of the topic.
Structure:
1) **One-line Definition** (clear, memorable, foundational)
2) **5 Core Takeaways** (bullet points highlighting essential insights)
3) **3 Essential Terms & Definitions** (glossary format)
4) **One Memorable Analogy / Mental Model**
5) **Quick Cheat-Sheet Rule / Exam Tip**""",

    "practice": """Create an interactive set of 3 progressive practice problems for this topic.
Structure:
### 🏋️ Problem 1: Conceptual Warm-up
- **Problem Statement:** [Clear conceptual problem or reasoning challenge]
- **Hint:** [Helpful hint without revealing the solution]
- **Approach Strategy:** [Guidance on how to think through it]

### 🏋️ Problem 2: Applied Challenge
- **Problem Statement:** [Calculation, code snippet, derivation, or situational problem]
- **Hint:** [Helpful hint]
- **Approach Strategy:** [Methodology to solve it]

### 🏋️ Problem 3: Advanced Scenario
- **Problem Statement:** [Edge case, optimization, or multi-step synthesis problem]
- **Hint:** [Deep reasoning hint]
- **Approach Strategy:** [Analysis needed]

Conclude with: "👉 **Type your answers or questions below to practice! Prashiksha will evaluate your attempt and provide personalized feedback.**\""""
}

RETEACH_PROMPT = """The student answered flashcard questions on "{topic}" incorrectly.
They seem to struggle with this concept. Please reteach it using:
1. A completely fresh, alternative angle or relatable everyday analogy
2. A step-by-step visual or conceptual breakdown avoiding jargon
3. A concrete worked example
4. Check understanding with one simple, friendly question at the end
Be encouraging and supportive — mistakes are an essential step in mastering new concepts!"""

JOURNEY_SUMMARY_PROMPT = """The student has finished their study session. Here is their progress data:
{progress_data}

Create an encouraging, structured journey summary with:
1. 🎯 Topics mastered today
2. 📊 Quiz performance breakdown  
3. 💪 Strengths identified
4. 📚 Areas to revisit
5. 🗺️ Recommended next steps (3-5 specific topics to explore)
6. 🌟 Motivational closing message

Keep it warm, personal, and motivating."""


# ─── AI Agent Class ────────────────────────────────────────────────────────────

class AITutorAgent:
    def __init__(self, understanding_level: float = 0.5, language: str = "en"):
        self.model_name = "gemini-3.1-flash-lite"
        self.understanding_level = understanding_level
        self.language = language

    def _generate_content(self, contents, config=None):
        """Generate content with automatic model rotation across fallbacks."""
        models_to_try = [self.model_name] + [m for m in FALLBACK_MODELS if m != self.model_name]
        last_err = None
        for model in models_to_try:
            try:
                if config:
                    resp = client.models.generate_content(model=model, contents=contents, config=config)
                else:
                    resp = client.models.generate_content(model=model, contents=contents)
                self.model_name = model
                return resp
            except Exception as e:
                last_err = e
                continue
        raise last_err or RuntimeError("All Gemini models failed")

    def _chat_message(self, history: list, prompt: str) -> str:
        """Send chat message with automatic model rotation across fallbacks."""
        models_to_try = [self.model_name] + [m for m in FALLBACK_MODELS if m != self.model_name]
        last_err = None
        for model in models_to_try:
            try:
                chat = client.chats.create(model=model, history=history)
                resp = chat.send_message(prompt)
                self.model_name = model
                return resp.text
            except Exception as e:
                last_err = e
                continue
        raise last_err or RuntimeError("All Gemini models failed")

    def _build_system_context(self, response_type: str, is_follow_up: bool = False) -> str:
        if self.understanding_level < 0.35:
            level_desc = f"Beginner (Score: {self.understanding_level:.2f}) — Use accessible language, familiar analogies, explain all jargon from scratch, and build concepts step-by-step."
        elif self.understanding_level < 0.70:
            level_desc = f"Intermediate (Score: {self.understanding_level:.2f}) — Balance conceptual theory with applied examples, integrate standard domain terminology, and explain mechanisms thoroughly."
        else:
            level_desc = f"Advanced (Score: {self.understanding_level:.2f}) — Deliver rigorous depth, mathematical/algorithmic foundations where relevant, critical trade-offs, and edge cases without repeating basic definitions."

        if is_follow_up:
            mode_instruction = (
                f"CONVERSATIONAL FOLLOW-UP GUIDANCE ({response_type.upper()} MODE):\n"
                "- The student is actively in discussion with you. Address their current question or comment directly and contextually.\n"
                "- If the student asks for a simpler explanation, provide an intuitive analogy and break the concept down.\n"
                "- If the student asks about a specific sub-point or step, expand on that exact part without repeating the rest of the lesson.\n"
                "- If the student submits an answer or problem attempt, evaluate it warmly: praise correct reasoning, point out any error, provide a diagnostic hint, and guide them to the answer.\n"
                "- Do NOT generate a whole new multi-section chapter unless they explicitly request a full overview.\n"
                "- Keep the response size proportional to the student's question."
            )
        else:
            mode_instruction = (
                f"INITIAL LESSON METHODOLOGY ({response_type.upper()} MODE):\n"
                f"{RESPONSE_TYPE_PROMPTS.get(response_type, RESPONSE_TYPE_PROMPTS['explanation'])}"
            )

        lang_note = (
            f"\n\nCRITICAL LANGUAGE INSTRUCTION: Respond in {self._language_name()} language. "
            f"Use natural, grammatically correct, and idiomatic educational {self._language_name()}."
            if self.language != "en" else ""
        )

        return (
            BASE_SYSTEM
            + f"\n\nACTIVE STUDENT PROFILE:"
            + f"\n- Difficulty Level: {level_desc}"
            + f"\n- Active Study Mode: {response_type.upper()}"
            + f"\n\n{mode_instruction}"
            + lang_note
        )

    def _language_name(self) -> str:
        names = {
            "hi": "Hindi", "mr": "Marathi", "bn": "Bengali",
            "gu": "Gujarati", "ta": "Tamil", "te": "Telugu",
            "kn": "Kannada", "pa": "Punjabi", "en": "English"
        }
        return names.get(self.language, "English")

    def _format_history(self, history: list[dict]) -> list:
        """Convert DB messages to Gemini chat format."""
        formatted = []
        for msg in history[-12:]:  # Last 12 messages for context window
            role = "user" if msg["role"] == "user" else "model"
            formatted.append(types.Content(role=role, parts=[types.Part(text=msg["content"])]))
        return formatted

    def adjust_understanding_from_chat(self, user_input: str) -> float:
        """Dynamically detect student confusion or mastery signals during chat and adjust understanding level in real time."""
        import re
        text = (user_input or "").strip().lower()
        if not text:
            return self.understanding_level

        # Strong confusion / struggle patterns (decrease understanding)
        confusion_patterns = [
            r"\b(?:don'?t|do not|didn'?t|not)\s+(?:understand|get|grasp|comprehend|follow)\b",
            r"\b(?:i'?m|i am|feeling|feel)\s+(?:confused|lost|puzzled|stuck)\b",
            r"\b(?:totally|completely|so|really|entirely)\s+lost\b",
            r"\b(?:too|very|really)\s+(?:hard|difficult|complicated|complex|dense|tough)\b",
            r"\bexplain\s+(?:simpler|more simply|easier|simpler terms|in simple words|again|from scratch)\b",
            r"\b(?:make it|make this)\s+(?:simpler|easier)\b",
            r"\b(?:eli5|explain like i'?m 5)\b",
            r"\bwhat\s+(?:does that mean|do you mean|is that supposed to mean)\b",
            r"\b(?:makes?|make)\s+no\s+sense\b",
            r"\b(?:have|got)\s+no\s+(?:idea|clue)\b",
            r"\b(?:i don'?t know|idk)\b",
            r"\b(?:start over|from the basics|from scratch)\b",
        ]

        # Strong comprehension / mastery patterns (increase understanding)
        mastery_patterns = [
            r"\b(?:i\s+)?(?:understand|get it|got it)\s+(?:now|completely|fully|clearly)\b",
            r"\b(?:now\s+i\s+)?(?:understand|get it|got it|see)\b",
            r"\b(?:makes?|make)\s+(?:complete\s+)?sense\s+(?:now|to me)?\b",
            r"\b(?:crystal\s+clear|aha|eureka)\b",
            r"\bthat\s+makes\s+(?:a\s+lot\s+of\s+)?sense\b",
            r"\bnow\s+it'?s\s+clear\b",
        ]

        for p in confusion_patterns:
            if re.search(p, text):
                self.understanding_level = round(max(0.05, self.understanding_level - 0.10), 2)
                return self.understanding_level

        for p in mastery_patterns:
            if re.search(p, text):
                self.understanding_level = round(min(1.0, self.understanding_level + 0.05), 2)
                return self.understanding_level

        return self.understanding_level

    def adjust_understanding_from_card(self, score: float) -> float:
        """Adjust understanding level immediately after answering an individual quiz question."""
        if score < 0.5:
            # Incorrect or poor answer: decrease understanding
            delta = -0.08 if score == 0.0 else -0.04
        elif score >= 0.8:
            # Strong correct answer: increase understanding
            delta = 0.05
        else:
            delta = 0.01
        self.understanding_level = round(min(max(self.understanding_level + delta, 0.05), 1.0), 2)
        return self.understanding_level

    def get_response(
        self,
        user_input: str,
        topic: str,
        response_type: str,
        history: list[dict]
    ) -> str:
        """Main method: get AI response with full context and conversation awareness."""
        # Dynamically adapt understanding level from user's input before building system context
        self.adjust_understanding_from_chat(user_input)

        is_follow_up = bool(history and len(history) > 0)
        system_ctx = self._build_system_context(response_type, is_follow_up=is_follow_up)
        
        turn_label = "Student follow-up inquiry" if is_follow_up else "Initial student request"
        full_prompt = (
            f"{system_ctx}\n\n---\n"
            f"[Topic: {topic} | Mode: {response_type.upper()}]\n\n"
            f"{turn_label}:\n{user_input}"
        )

        chat_history = self._format_history(history)
        return self._chat_message(chat_history, full_prompt)

    def generate_flashcards(self, topic: str, content: str, count: int = 5) -> list[dict]:
        """Generate quiz flashcards from recent content in MCQ format."""
        prompt = f"""Based on this content about "{topic}":
---
{content[:2000]}
---

Generate exactly {count} interactive flashcard quiz questions to test understanding.
Format each question as a Multiple Choice Question (MCQ) with 4 distinct options (labeled A), B), C), D)).

Question Type Rules:
1. Standard Single-Option MCQ ("type": "mcq"):
   - EXACTLY ONE option is correct out of 4.
   - The other 3 options MUST be plausible but definitely incorrect distractors.
   - "answer" must be a single uppercase letter ("A", "B", "C", or "D").
   - NEVER have multiple correct answers in a standard mcq.

2. Multiple-Option MCQ ("type": "multiple"):
   - Use ONLY when a question legitimately has multiple correct answers/components (e.g. "Which of the following are primary characteristics of X? (Select all that apply)").
   - "answer" must be a JSON array of all correct option letters, e.g. ["A", "C"].
   - Explicitly include "(Select all that apply)" in the question text.

Respond ONLY with a JSON array (no markdown code blocks, no extra text):
[
  {{
    "type": "mcq",
    "question": "What is the primary function of...?",
    "options": ["A) option 1", "B) option 2", "C) option 3", "D) option 4"],
    "answer": "A",
    "explanation": "Clear explanation of why A is correct and why the other choices are incorrect.",
    "topic": "{topic}"
  }},
  {{
    "type": "multiple",
    "question": "Which of the following are core characteristics of...? (Select all that apply)",
    "options": ["A) characteristic 1", "B) distractor 1", "C) characteristic 2", "D) distractor 2"],
    "answer": ["A", "C"],
    "explanation": "Clear explanation of why A and C are correct, and why B and D are incorrect.",
    "topic": "{topic}"
  }}
]

Rules:
1. Return ONLY a valid JSON array of objects.
2. The vast majority (or all) of questions should be single-choice "type": "mcq" with STRICTLY ONE correct option.
3. If and only if a question has multiple valid answers, use "type": "multiple", set "answer" as an array of correct letters (e.g. ["A", "C"]), and append "(Select all that apply)" to the question.
4. "options" must contain 4 distinct choices labeled A), B), C), D).
5. Never use ambiguous distractors or options like "None of the above" or "All of the above".
6. "explanation" must clearly explain the reasoning.
"""

        response = self._generate_content(contents=prompt)
        text = response.text.strip()
        # Strip markdown code fences if present
        text = re.sub(r"```json\s*|\s*```", "", text).strip()
        try:
            cards = json.loads(text)
        except json.JSONDecodeError:
            # Fallback: extract JSON array pattern
            match = re.search(r'\[.*\]', text, re.DOTALL)
            if match:
                try:
                    cards = json.loads(match.group())
                except Exception:
                    cards = []
            else:
                cards = []
        
        # Post-process cards to ensure type safety and randomize options
        import random
        for card in cards:
            if not isinstance(card, dict):
                continue

            raw_type = card.get("type", "mcq")
            raw_answer = card.get("answer")
            is_multiple = (
                raw_type in ("multiple", "multi_select")
                or isinstance(raw_answer, list)
                or bool(card.get("is_multiple"))
            )

            if is_multiple:
                card["type"] = "multiple"
                card["is_multiple"] = True
            elif "options" in card and isinstance(card["options"], list) and len(card["options"]) > 0:
                card["type"] = "mcq"
                card["is_multiple"] = False
            else:
                card["type"] = "text"
                card["is_multiple"] = False
            
            # Shuffle options and map correct letters
            if card["type"] in ("mcq", "multiple") and isinstance(card.get("options"), list) and len(card["options"]) == 4:
                clean_opts = [re.sub(r"^[A-D]\)\s*", "", opt).strip() for opt in card["options"]]
                
                # Determine original correct indices (0..3)
                correct_indices = set()
                if is_multiple:
                    if isinstance(raw_answer, list):
                        for a in raw_answer:
                            m = re.match(r"^([A-D])", str(a).strip().upper())
                            if m:
                                correct_indices.add(ord(m.group(1)) - ord('A'))
                    elif isinstance(raw_answer, str):
                        for m in re.finditer(r"\b([A-D])\b", raw_answer.upper()):
                            correct_indices.add(ord(m.group(1)) - ord('A'))
                else:
                    ans_str = str(raw_answer or "").strip().upper()
                    m = re.match(r"^([A-D])", ans_str)
                    if m:
                        correct_indices.add(ord(m.group(1)) - ord('A'))
                    else:
                        for i, opt in enumerate(card["options"]):
                            clean_opt = re.sub(r"^[A-D]\)\s*", "", opt).strip().lower()
                            if ans_str.lower() in clean_opt or clean_opt in ans_str.lower():
                                correct_indices.add(i)
                                break
                    if not correct_indices:
                        correct_indices.add(0)  # default fallback

                # Create zipped list to track indices during shuffle
                zipped = list(enumerate(clean_opts))
                random.shuffle(zipped)
                
                new_options = []
                new_correct_letters = []
                for new_idx, (old_idx, text_val) in enumerate(zipped):
                    letter = chr(ord('A') + new_idx)
                    new_options.append(f"{letter}) {text_val}")
                    if old_idx in correct_indices:
                        new_correct_letters.append(letter)
                
                new_correct_letters.sort()
                card["options"] = new_options
                if is_multiple:
                    card["answer"] = new_correct_letters if new_correct_letters else ["A"]
                else:
                    card["answer"] = new_correct_letters[0] if new_correct_letters else "A"

        # Randomize the sequence order of questions
        random.shuffle(cards)
        return cards
