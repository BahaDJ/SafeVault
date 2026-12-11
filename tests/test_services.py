import string

import pytest

from security.password_generator import AMBIGUOUS, SYMBOLS, generate_password
from services.password_strength import evaluate_password
from services.settings_service import SettingsService


def test_generator_length_and_groups():
    for _ in range(50):
        pw = generate_password(16)
        assert len(pw) == 16
        assert any(c in string.ascii_uppercase for c in pw)
        assert any(c in string.ascii_lowercase for c in pw)
        assert any(c in string.digits for c in pw)
        assert any(c in SYMBOLS for c in pw)


def test_generator_only_digits_and_no_ambiguous():
    pw = generate_password(30, uppercase=False, lowercase=False, symbols=False, exclude_ambiguous=True)
    assert pw.isdigit() and not set(pw) & AMBIGUOUS


def test_generator_is_random():
    assert len({generate_password(20) for _ in range(100)}) == 100


@pytest.mark.parametrize("kwargs", [dict(length=4), dict(length=500),
                                    dict(uppercase=False, lowercase=False, digits=False, symbols=False)])
def test_generator_validation(kwargs):
    with pytest.raises(ValueError):
        generate_password(**kwargs)


@pytest.mark.parametrize("pw,max_score", [("", 0), ("password123", 1), ("aaaaaaaaaaaa", 1),
                                          ("azerty12345!", 2), ("abcd1234ABCD", 2)])
def test_weak_passwords(pw, max_score):
    assert evaluate_password(pw).score <= max_score


def test_strong_password():
    result = evaluate_password("vR7#qLp2!xMz9&Tw")
    assert result.score == 4 and result.label == "Très fort"


def test_strength_feedback_is_french():
    assert "12 caractères" in " ".join(evaluate_password("Ab1!").feedback)


def test_settings_defaults_and_bounds(db):
    settings = SettingsService(db)
    assert settings.auto_lock_minutes == 5
    settings.auto_lock_minutes = 10
    assert settings.auto_lock_minutes == 10
    with pytest.raises(ValueError):
        settings.clipboard_clear_seconds = 1
    db.set_setting("clipboard_clear_seconds", "garbage")
    assert settings.clipboard_clear_seconds == 20
