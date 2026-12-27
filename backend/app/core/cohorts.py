import re
import unicodedata
from string import ascii_uppercase


BRANCHES = {
    "CSE": "Computer Science & Engineering",
    "ISE": "Information Science & Engineering",
    "IT": "Information Technology",
    "ECE": "Electronics & Communication Engineering",
    "EEE": "Electrical & Electronics Engineering",
    "ME": "Mechanical Engineering",
    "CE": "Civil Engineering",
    "AIML": "Artificial Intelligence & Machine Learning",
    "CSE-AI": "Computer Science & Engineering (AI)",
    "CSE-AIML": "Computer Science & Engineering (AI & ML)",
    "CSE-DS": "Computer Science & Engineering (Data Science)",
    "CSE-CS": "Computer Science & Engineering (Cyber Security)",
    "BT": "Biotechnology",
    "RA": "Robotics & Artificial Intelligence",
    "VLSI": "Electronics Engineering (VLSI Design & Technology)",
    "ACT": "Artificial Intelligence & Cloud Technology",
    "MCA": "Master of Computer Applications",
    "MBA": "Master of Business Administration",
}


def text_key(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).replace("&", " and ")
    return re.sub(r"[^a-z0-9]", "", text.casefold())


BRANCH_KEYS = {text_key(value): name for code, name in BRANCHES.items() for value in (code, name)}
BRANCH_KEYS.update({
    "computerscience": BRANCHES["CSE"], "computerengineering": BRANCHES["CSE"],
    "cseartificialintelligenceandml": BRANCHES["CSE-AIML"],
    "electronicsengineering": BRANCHES["ECE"],
})


def normalize_branch(value: str) -> str:
    label = BRANCH_KEYS.get(text_key(value))
    if not label:
        raise ValueError("Choose a supported branch.")
    return label


def normalize_section(value: str) -> str:
    section = re.sub(r"^(?:section|sec)\s*[-.:]?\s+", "", unicodedata.normalize("NFKC", value).strip(), flags=re.I)
    section = section.upper()
    if len(section) != 1 or section not in ascii_uppercase:
        raise ValueError("Choose a section from A to Z.")
    return section


def normalize_semester(value) -> int:
    if isinstance(value, str):
        value = re.sub(r"^(?:semester|sem)\s*|(?:st|nd|rd|th)$", "", value.strip(), flags=re.I)
    if isinstance(value, bool) or not re.fullmatch(r"\d{1,2}", str(value)):
        raise ValueError("Enter a semester from 1 to 12.")
    semester = int(value)
    if not 1 <= semester <= 12:
        raise ValueError("Enter a semester from 1 to 12.")
    return semester
