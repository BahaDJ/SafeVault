"""Heuristic password strength estimate with French feedback.

This is an indicative heuristic, not a complete security assessment.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

LABELS = ["Très faible", "Faible", "Moyen", "Fort", "Très fort"]

COMMON_WORDS = (
    "password", "motdepasse", "azerty", "qwerty", "admin", "welcome", "bienvenue",
    "letmein", "iloveyou", "soleil", "bonjour", "dragon", "monkey", "football", "secret",
)
SEQUENCES = ("abcdefghijklmnopqrstuvwxyz", "0123456789", "azertyuiop", "qwertyuiop", "qsdfghjklm", "asdfghjkl")


@dataclass
class StrengthResult:
    score: int  # 0..4
    label: str
    feedback: list[str] = field(default_factory=list)


def _has_sequence(lower: str, size: int = 4) -> bool:
    for seq in SEQUENCES:
        for i in range(len(seq) - size + 1):
            chunk = seq[i:i + size]
            if chunk in lower or chunk[::-1] in lower:
                return True
    return False


def evaluate_password(password: str) -> StrengthResult:
    if not password:
        return StrengthResult(0, LABELS[0], ["Saisissez un mot de passe."])
    feedback: list[str] = []
    lower = password.lower()
    classes = sum(bool(re.search(p, password)) for p in (r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z0-9]"))

    points = 0
    length = len(password)
    points += 0 if length < 8 else 1 if length < 12 else 2 if length < 16 else 3
    points += max(classes - 1, 0)  # 0..3

    if length < 12:
        feedback.append("Utilisez au moins 12 caractères.")
    if classes < 3:
        feedback.append("Mélangez majuscules, minuscules, chiffres et symboles.")
    if any(word in lower for word in COMMON_WORDS):
        points -= 3
        feedback.append("Évitez les mots courants (password, azerty…).")
    if re.search(r"(.)\1\1", password):
        points -= 1
        feedback.append("Évitez les caractères répétés (aaa, 111…).")
    if _has_sequence(lower):
        points -= 2
        feedback.append("Évitez les suites (abcd, 1234, azerty…).")
    if len(set(password)) < length / 2:
        points -= 1
        feedback.append("Utilisez des caractères plus variés.")

    score = max(0, min(4, round(points * 4 / 6)))
    if not feedback:
        feedback.append("Bon mot de passe.")
    return StrengthResult(score, LABELS[score], feedback)
