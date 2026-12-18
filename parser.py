"""Regex-based NLP engine: name, email, phone, skills (24-skill vocabulary)."""
import re

SKILLS = ["python", "java", "javascript", "c++", "sql", "html", "css", "flask",
          "django", "react", "node.js", "aws", "docker", "kubernetes", "git",
          "linux", "machine learning", "deep learning", "nlp", "tensorflow",
          "pandas", "numpy", "mongodb", "tableau"]

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"\+?\d[\d\s().-]{8,16}\d")
NAME_RE = re.compile(r"^[A-Z][a-zA-Z.'-]+(?:\s+[A-Z][a-zA-Z.'-]+){1,3}$")
NON_NAME = {"resume", "curriculum vitae", "cv", "profile", "summary", "objective"}


def parse_email(text):
    m = EMAIL_RE.search(text)
    return m.group(0).lower() if m else ""


def parse_phone(text):
    for m in PHONE_RE.finditer(text):
        digits = re.sub(r"\D", "", m.group(0))
        if 10 <= len(digits) <= 13:
            return m.group(0).strip()
    return ""


def parse_name(text):
    for line in text.splitlines()[:8]:
        line = line.strip()
        if line and line.lower() not in NON_NAME and "@" not in line and NAME_RE.match(line):
            return line
    return "Unknown"


def parse_skills(text):
    low = text.lower()
    found = []
    for s in SKILLS:
        if re.search(r"(?<![a-z0-9+])" + re.escape(s) + r"(?![a-z0-9+])", low):
            found.append(s)
    return found


def parse_resume(text):
    return {"name": parse_name(text), "email": parse_email(text),
            "phone": parse_phone(text), "skills": parse_skills(text)}
