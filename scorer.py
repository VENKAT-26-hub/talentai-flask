"""Multi-dimensional scoring: impact, brevity, style, soft skills (each 0-100)."""
import re

ACTION_VERBS = ["led", "built", "developed", "designed", "improved", "increased",
                "reduced", "launched", "created", "optimized", "delivered", "managed",
                "automated", "implemented", "achieved"]
SOFT = ["communication", "leadership", "teamwork", "collaboration", "problem solving",
        "adaptability", "creativity", "time management", "mentoring", "critical thinking"]
SECTIONS = ["education", "experience", "skills", "projects", "summary", "certifications"]
WEIGHTS = {"impact": 0.35, "brevity": 0.20, "style": 0.20, "soft_skills": 0.25}


def _clamp(x):
    return max(0, min(100, round(x)))


def impact_score(text):
    low = text.lower()
    verbs = sum(len(re.findall(r"\b" + v + r"\b", low)) for v in ACTION_VERBS)
    metrics = len(re.findall(r"\d+\s?%|\$\s?\d+|\b\d+x\b|\b\d{2,}\+?\s(?:users|clients|projects|customers)", low))
    return _clamp(verbs * 8 + metrics * 15)


def brevity_score(text):
    n = len(text.split())
    if 300 <= n <= 700:
        return 100
    if n < 300:
        return _clamp(n / 300 * 100)
    return _clamp(100 - (n - 700) / 10)


def style_score(text):
    low = text.lower()
    sections = sum(1 for s in SECTIONS if s in low)
    bullets = len(re.findall(r"^\s*[-•*]", text, re.M))
    has_contact = bool(re.search(r"@", text)) 
    return _clamp(sections * 12 + min(bullets, 8) * 4 + (10 if has_contact else 0))


def soft_skill_score(text):
    low = text.lower()
    return _clamp(sum(1 for s in SOFT if s in low) * 20)


def score_resume(text):
    s = {"impact": impact_score(text), "brevity": brevity_score(text),
         "style": style_score(text), "soft_skills": soft_skill_score(text)}
    s["overall"] = _clamp(sum(s[k] * w for k, w in WEIGHTS.items()))
    return s
