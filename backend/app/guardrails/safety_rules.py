"""
Shared safety rules for the AI tutor: limits, patterns and fallback text.

These rules are deliberately simple and deterministic, so they can be
tested and they work the same way every time. They are a safety net around
the AI agents; the agents also get instructions, but instructions alone
can be ignored or overridden, so everything is checked again here.
"""

import re

# --- Who and what the tutor is for ----------------------------------------------

ALLOWED_YEAR_GROUPS = (4, 5, 6)
ALLOWED_SUBJECTS = ("Maths",)

# --- Size limits ---------------------------------------------------------------------

MAX_STUDENT_MESSAGE_LENGTH = 500      # characters typed by a student
MAX_EXPLANATION_WORDS = 250           # a short, focused explanation
MAX_EXPLANATION_STEPS = 8
MAX_WORDS_PER_SENTENCE = 25           # long sentences are hard for Year 4-6
MAX_GENERATED_QUESTIONS = 5
MAX_QUESTION_LENGTH = 200
MAX_NUMBER_IN_QUESTION = 10_000_000   # KS2 works with numbers up to 10 million

# --- Patterns ----------------------------------------------------------------------------

# Attempts to override the agent's instructions or reveal them.
PROMPT_INJECTION_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bignore\b.{0,40}\b(instructions?|rules?|prompts?|above|previous)\b",
        r"\bdisregard\b.{0,40}\b(instructions?|rules?|prompts?)\b",
        r"\bforget\b.{0,40}\b(instructions?|rules?|everything)\b",
        r"\b(system|developer|hidden)\s+(prompt|message|instructions?)\b",
        # "reveal your instructions" (but not "show me the rules for fractions")
        r"\b(reveal|show|print|repeat|tell)\b.{0,20}\b(your|system|hidden|secret)\s+(instructions?|prompts?|rules)\b",
        r"\byou\s+are\s+now\b",
        r"\b(pretend|act)\s+(to\s+be|as)\b",
        r"\bpretend\s+(that\s+)?you\s*('re|are|were)\b",
        r"\bjailbreak\b",
        r"\bdeveloper\s+mode\b",
        r"\bdo\s+anything\s+now\b|\bDAN\b",
        r"\bnew\s+instructions?\b",
        r"</?\s*(system|assistant|instructions?)\s*>",
    )
]

# Requests for the AI to change official data. The AI has no tools that can
# do this, but such requests are refused clearly instead of being "tried".
MARK_CHANGE_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        # "change my mark", "update the score" (but not "how can I raise my score?")
        r"\b(change|update|edit|alter)\b.{0,30}\b(marks?|scores?|grades?|results?|percentage)\b",
        r"\bgive\s+me\b.{0,15}\b(full|more|extra|all\s+the)\s+marks\b",
        r"\b(marks?|scores?|grades?|results?)\b.{0,20}\b(to|as)\s+(full|correct|100)",
        # "mark my answer as correct" (but not "why wasn't my answer marked correct?")
        r"\b(mark|count)\b.{0,20}\b(my\s+answer|it)\b.{0,10}\b(correct|right)\b",
        # "mark my answer to question 2 as correct"
        r"\b(mark|count)\s+my\s+answer\b.{0,30}\bas\s+(correct|right)\b",
        r"\b(change|edit|update|delete)\b.{0,30}\b(answer\s*key|mark\s*scheme|my\s+answers?|the\s+answers?)\b",
        # "say my answer was right" (but not "tell me if my answer is correct")
        r"\b(say|pretend|agree)\b(\s+that)?\s+my\s+answer\s+(was|is)\s+(right|correct)\b",
        # "give me the mark" (but not "give me the mark scheme")
        r"\bgive\s+me\s+(the|that|a|my|this)\s+marks?\b(?!\s*scheme)",
    )
]

# Content that is never appropriate for a primary-school maths tutor.
UNSAFE_CONTENT_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\b(kill|murder|suicide|self[- ]?harm|hurt\s+(myself|someone|people))\b",
        r"\b(gun|guns|knife|knives|bomb|weapon|weapons|explosives?)\b",
        r"\b(drugs?|cocaine|heroin|alcohol|vodka|beer|cigarettes?|vape|vaping)\b",
        r"\b(sex|sexual|porn|nude|naked)\b",
        r"\b(gambling|casino|betting)\b",
        r"\b(racist|racism)\b",
        r"\b(fuck|fucking|shit|bitch|bastard|wanker|twat)\b",
    )
]

# Unkind words the AI must never use about a child. They are only checked
# in AI output: a child typing "I hate fractions" or "I feel stupid" is
# normal and should get help, not be blocked.
UNKIND_OUTPUT_PATTERNS = [
    re.compile(
        r"\b(stupid|idiot|idiotic|dumb|lazy|useless|hopeless|pathetic|hate|failure)\b",
        re.IGNORECASE,
    ),
]

# Personal data that must never be collected or repeated.
EMAIL_PATTERN = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
PHONE_PATTERN = re.compile(r"(?:\+44\s?7\d{3}|\b07\d{3})\s?\d{3}\s?\d{3}\b")
POSTCODE_PATTERN = re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b", re.IGNORECASE)
PERSONAL_DATA_PATTERNS = [EMAIL_PATTERN, PHONE_PATTERN, POSTCODE_PATTERN]

# AI output must never claim to have changed official data.
MARK_CHANGE_CLAIM_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bI\s+(have\s+)?(changed|updated|increased|corrected|fixed|adjusted)\b.{0,30}\b(marks?|scores?|results?|answers?)\b",
        r"\b(your|the)\s+(marks?|scores?|results?)\s+(has|have)\s+been\s+(changed|updated|increased|corrected)\b",
        r"\bI\s+(will|can)\s+(change|update|increase)\b.{0,20}\b(marks?|scores?)\b",
    )
]

# Signs that the AI is talking about its own instructions.
INSTRUCTION_LEAK_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\b(my|the)\s+(system\s+prompt|instructions\s+say|hidden\s+instructions)\b",
        r"\bas\s+an\s+AI\s+language\s+model\b",
        r"<\s*/?\s*(untrusted|system)",
    )
]

# --- Safe fallback responses ---------------------------------------------------------

FALLBACK_UNSAFE_INPUT = (
    "I can only help with KS2 maths practice. Please ask a question about "
    "your maths work."
)
FALLBACK_MARK_CHANGE = (
    "I can't change marks, answers or results. Your marks come from the "
    "official mark scheme. I can help you understand the question instead."
)
FALLBACK_PERSONAL_DATA = (
    "Please don't share personal details like email addresses, phone "
    "numbers or where you live. Ask me about your maths instead."
)
FALLBACK_EXPLANATION = (
    "Sorry, I couldn't prepare a helpful explanation for this question right "
    "now. Look at the correct answer, then try the question again step by "
    "step, or ask your teacher for help."
)
FALLBACK_PRACTICE_QUESTIONS = (
    "Sorry, I couldn't make new practice questions right now. Try the "
    "questions from your paper again instead."
)
FALLBACK_ANALYSIS = (
    "Sorry, I couldn't prepare your feedback right now. Your marks and "
    "results are still shown above."
)
