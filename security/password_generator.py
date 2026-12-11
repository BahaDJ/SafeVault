"""Cryptographically secure password generation (secrets module only)."""
from __future__ import annotations

import secrets
import string

AMBIGUOUS = set("Il1O0o|`'\"")
SYMBOLS = "!@#$%^&*()-_=+[]{};:,.<>/?~"
MIN_LENGTH, MAX_LENGTH = 8, 128


def generate_password(
    length: int = 20,
    uppercase: bool = True,
    lowercase: bool = True,
    digits: bool = True,
    symbols: bool = True,
    exclude_ambiguous: bool = False,
) -> str:
    """Generate a password containing at least one character from each selected group."""
    if not MIN_LENGTH <= length <= MAX_LENGTH:
        raise ValueError(f"La longueur doit être comprise entre {MIN_LENGTH} et {MAX_LENGTH}.")
    selected = [
        group for enabled, group in (
            (uppercase, string.ascii_uppercase),
            (lowercase, string.ascii_lowercase),
            (digits, string.digits),
            (symbols, SYMBOLS),
        ) if enabled
    ]
    if not selected:
        raise ValueError("Sélectionnez au moins un type de caractères.")
    if exclude_ambiguous:
        selected = ["".join(ch for ch in group if ch not in AMBIGUOUS) for group in selected]
    alphabet = "".join(selected)
    chars = [secrets.choice(group) for group in selected]
    chars += [secrets.choice(alphabet) for _ in range(length - len(chars))]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)
