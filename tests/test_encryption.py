import pytest
from cryptography.fernet import Fernet

from security.encryption import DecryptionError, VaultCipher
from security.vault_auth import create_verification_token, verify_token


@pytest.fixture
def cipher():
    return VaultCipher(Fernet.generate_key())


def test_round_trip_unicode(cipher):
    text = "Mot de passe é€ 🔐 fictif"
    assert cipher.decrypt(cipher.encrypt(text)) == text


def test_ciphertext_does_not_contain_plaintext(cipher):
    assert b"fictif-secret" not in cipher.encrypt("fictif-secret")


def test_random_iv_gives_different_tokens(cipher):
    assert cipher.encrypt("same") != cipher.encrypt("same")


def test_wrong_key_rejected(cipher):
    token = cipher.encrypt("data")
    with pytest.raises(DecryptionError):
        VaultCipher(Fernet.generate_key()).decrypt(token)


def test_modified_ciphertext_rejected(cipher):
    token = bytearray(cipher.encrypt("data"))
    token[len(token) // 2] ^= 0x01
    with pytest.raises(DecryptionError):
        cipher.decrypt(bytes(token))


def test_garbage_rejected(cipher):
    with pytest.raises(DecryptionError):
        cipher.decrypt(b"not a token")


def test_verification_token(cipher):
    token = create_verification_token(cipher)
    assert verify_token(cipher, token)
    assert not verify_token(VaultCipher(Fernet.generate_key()), token)
    assert not verify_token(cipher, cipher.encrypt("other value"))
