# SafeVault — Security Architecture

This document describes how SafeVault protects stored credentials, what it defends against, and where its protection stops. **SafeVault is not claimed to be completely secure.**

## 1. Overview

```
master password ──PBKDF2-HMAC-SHA256 (600 000 it., 16-byte random salt)──► 32-byte key
                                                                          │ (memory only)
                                                                          ▼
                    Fernet(key) ──encrypt──► website, URL, username, password, notes ──► SQLite
                                └─encrypt──► fixed verification token ──────────────────► SQLite
```

Stored on disk in `vault_config`: the salt, the KDF name, the iteration count, the encrypted verification token and the creation date.

Never stored anywhere: the master password, the derived key, or any plaintext credential field.

## 2. PBKDF2 key derivation (`security/key_derivation.py`)

- Uses PBKDF2-HMAC-SHA256 from the `cryptography` library, producing a 32-byte output. The output is URL-safe Base64 encoded because that is the key format Fernet expects.
- **600,000 iterations**, as recommended by OWASP (2023) for PBKDF2-HMAC-SHA256. One derivation took about 0.17 s on the development machine. Each wrong guess costs an attacker the same amount of work.
- The function refuses an empty password, a salt shorter than 16 bytes, or fewer than 100,000 iterations. This blocks a downgraded configuration slipped into the database.
- The iteration count is stored per vault, so it can be raised later without breaking existing vaults.
- PBKDF2 is not memory-hard. Argon2id or scrypt would resist GPU attacks better, but the project brief specifies PBKDF2.

## 3. Salt

- 16 random bytes from `secrets.token_bytes`, which draws on the operating system's secure random generator. A new salt is generated for each vault and again on every master password change.
- The salt is not secret. Its job is to stop precomputed (rainbow table) attacks and to make two vaults with the same master password use different keys.

## 4. Fernet encryption (`security/encryption.py`)

- Fernet is **AES-128 in CBC mode with PKCS7 padding, authenticated by HMAC-SHA256** (encrypt-then-MAC). The 32-byte key is split into a 16-byte signing key and a 16-byte AES-128 encryption key. **It is not AES-256.**
- Each token gets a fresh random 128-bit IV, so encrypting the same value twice produces different ciphertexts (this is tested).
- Every token is authenticated before decryption. A wrong key, modified bytes or garbage input raises `InvalidToken`, which SafeVault converts to `DecryptionError`. The error message contains no key or data, and the failure is always reported, never ignored.
- Each sensitive field is encrypted on its own: website name, URL, username, password and notes. No custom cryptography is used.
- Fernet tokens carry their creation timestamp in clear text in the token header.

## 5. Master password verification (`security/vault_auth.py`)

- **At creation**: generate a salt, derive the key, encrypt the constant `SafeVault-verification-token-v1`, and store the token.
- **At unlock**: re-derive the key with the stored salt and decrypt the token. The vault unlocks only if HMAC authentication succeeds and the plaintext matches the constant, compared in constant time with `hmac.compare_digest`.
- No password hash or other reusable verifier is stored. Testing a guess requires the full 600,000-iteration derivation.
- **Online guessing**: after 3 failures the unlock button is disabled for 2, 4, 8 … up to 60 seconds. This only slows someone at the keyboard. An attacker with a copy of the database file can guess offline, where only the iteration count protects the vault.

## 6. Key management and storage location

- The derived key exists only inside a `Fernet` object held by `VaultService._cipher`. Locking the vault sets that reference to `None`, and all services then raise `VaultLockedError`.
- `CredentialService` keeps no plaintext cache. Each read decrypts from the database, so access ends the moment the key reference is dropped.
- When the vault locks (manually, on close or after inactivity), the UI:
  - closes every open dialog, and the add/edit dialog wipes its fields;
  - empties the table, the dashboard and the generator output;
  - clears the change-password fields;
  - clears the clipboard if it still holds a password SafeVault copied.
- The database and log live in `%LOCALAPPDATA%\SafeVault`. That folder is protected by per-user NTFS permissions and is never synced. The source folder sits inside **OneDrive**, so a vault stored there would have been uploaded to the cloud, where anyone who obtained it could brute-force it offline.

**Python memory limitations (honest statement):** Python strings and bytes are immutable and garbage collected. Dropping a reference does **not** guarantee that the key, the master password or decrypted values are overwritten in RAM. Copies may remain in freed memory, in Qt widget buffers, or in the Windows page file or hibernation file until that memory is reused. SafeVault limits how long secrets live and how many references to them exist, but it cannot guarantee memory erasure.

## 7. Database protection (`database/db_manager.py`)

- Every query is parameterized (`?` placeholders). The only f-string in the SQL inserts a constant column list, never user input. A test stores `'; DROP TABLE credentials; --` and reads it back as plain data.
- Writes run inside transactions (`with conn:`). A master password change re-encrypts every entry and replaces the vault configuration in **one** transaction. Any failure rolls back everything, so the vault can never be half re-keyed.
- `PRAGMA secure_delete = ON` overwrites freed pages, so old ciphertext from updated or deleted entries is not left in free space. This is defence in depth, since that data was only ever ciphertext. It is not covered by a test.
- The `vault_config` table allows only one row (`CHECK (id = 1)`), so a second vault cannot be created over the first.
- **SafeVault uses ordinary SQLite, which does not encrypt the whole database.** Anyone with the file can see:
  - the table structure;
  - the number of entries;
  - creation and modification timestamps;
  - the approximate length of each ciphertext, which roughly reveals plaintext length;
  - the KDF parameters, the salt and the non-sensitive settings.

## 8. Logging

- Logs record events only: application start, vault created/unlocked/locked, unlock failed (with the attempt number), and credential created/updated/deleted (by numeric id).
- They never contain passwords, keys, site names or usernames. A test runs a full workflow and asserts that none of these values appear in the captured logs.
- `Credential.__repr__` prints only the id, so a traceback cannot leak field values.

## 9. Clipboard

- Copied passwords are cleared after a configurable delay (default 20 s), and only if the clipboard still holds SafeVault's copy. Anything you copied since is left alone. Locking the vault also clears the clipboard.
- The data is tagged with the Windows formats `ExcludeClipboardContentFromMonitorProcessing`, `CanIncludeInClipboardHistory=0` and `CanUploadToCloudClipboard=0`. These ask Windows clipboard history (Win+V), cloud clipboard and well-behaved clipboard managers to skip the content.
- **Limitations:**
  - Any program running as the same user can read the clipboard while the password is on it.
  - Third-party clipboard managers may ignore the exclusion flags.
  - If SafeVault is killed before the timer fires, the password stays on the clipboard.

## 10. Threat model

| Threat | Mitigation | Residual risk |
|---|---|---|
| Stolen or copied database file (lost laptop, backup, sync) | All sensitive fields encrypted; 600k-iteration PBKDF2; random salt | Offline brute force of a weak master password; metadata leak (see §7) |
| Someone at an unlocked, unattended PC | Auto-lock after inactivity, manual lock (`Ctrl+L`), passwords hidden by default | Window of exposure until auto-lock fires |
| Shoulder surfing | Passwords masked; revealed only per row on click | User reveals in public |
| Online guessing at the unlock screen | PBKDF2 cost plus increasing delay | None significant |
| Database tampering (bit flips, swapped ciphertext) | Fernet HMAC rejects modified tokens; errors are surfaced | An attacker can delete rows or swap whole tokens between rows or fields, because tokens are not bound to their row id |
| SQL injection via input | Parameterized queries only | — |
| Secrets in logs or tracebacks | Event-only logging, safe `__repr__`, tests | — |
| Clipboard sniffing | Auto-clear, history/cloud exclusion flags | Same-user malware |
| **Malware or keylogger on the machine, admin or same-user attacker with memory access** | **Out of scope.** No desktop password manager can defend against a compromised OS. | Full compromise |

## 11. Known limitations and possible improvements

- PBKDF2 instead of a memory-hard KDF (Argon2id).
- Fernet uses AES-128, and tokens are not bound to their row id or column (no associated data). AES-GCM with associated data would close the token-swap gap.
- Metadata and ciphertext lengths are visible (see §7). SQLCipher would encrypt the whole file.
- Memory erasure cannot be guaranteed in Python (see §6).
- There is no recovery if the master password is lost. This is by design.
- There is no built-in backup or export. Copy the `.db` file yourself to back up; it stays encrypted.
- The strength meter is a heuristic and does not detect every weak password. It does not replace a breach check or a zxcvbn-style analysis.
