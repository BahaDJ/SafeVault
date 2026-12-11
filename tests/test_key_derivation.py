import base64

import pytest

from security.key_derivation import derive_key, generate_salt


def test_salt_is_random_and_sized():
    a, b = generate_salt(), generate_salt()
    assert len(a) == 16 and a != b


def test_key_is_deterministic_for_same_inputs():
    salt = generate_salt()
    assert derive_key("Some-Password-1", salt) == derive_key("Some-Password-1", salt)


def test_key_is_fernet_compatible():
    key = derive_key("Some-Password-1", generate_salt())
    assert len(base64.urlsafe_b64decode(key)) == 32


def test_different_salts_give_different_keys():
    assert derive_key("Some-Password-1", generate_salt()) != derive_key("Some-Password-1", generate_salt())


def test_different_passwords_give_different_keys():
    salt = generate_salt()
    assert derive_key("Some-Password-1", salt) != derive_key("Some-Password-2", salt)


@pytest.mark.parametrize(
    "password,salt,iterations",
    [("", b"x" * 16, 600_000), ("pw", b"short", 600_000), ("pw", b"x" * 16, 1000)],
)
def test_rejects_weak_parameters(password, salt, iterations):
    with pytest.raises(ValueError):
        derive_key(password, salt, iterations)
