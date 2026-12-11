# SafeVault — Project Status

Last updated: 2026-12-08 · Test suite: **64 passed** (`.venv\Scripts\python -m pytest -q`)

## Phase checklist

- [x] **Phase 1 — Setup & architecture**: Python 3.12.10 installed (user scope, via winget); `.venv` created; PySide6 6.12.1, cryptography 51.0.1 and pytest 9.2.0 installed. Modular package layout, `app/config.py`, `.gitignore`, `requirements.txt`.
- [x] **Phase 2 — Cryptographic core**: salt generation, PBKDF2 (600k iterations, measured at about 0.17 s), Fernet `VaultCipher`, verification token, `DecryptionError`. 15 tests.
- [x] **Phase 3 — Database layer**: schema (single-row `vault_config`, `credentials`, `settings`), parameterized CRUD, transactions, `secure_delete`. 21 tests in total at this point.
- [x] **Phase 4 — Vault authentication**: create/unlock/lock, key lifetime, lock listeners, retry back-off, restart with an existing vault. 34 tests in total.
- [x] **Phase 5 — Services**: credential CRUD and validation, in-memory search, recent accounts, generator, strength heuristic, settings, master password change. 62 tests in total.
- [x] **Phase 6 — GUI**: setup, unlock, dashboard, list, add/edit dialog, generator, settings; dark design system; toasts; auto-lock. Checked visually from real renders; an offscreen smoke test was added.
- [x] **Phase 7 — Hardening**:
  - code scan: no `random`, MD5, SHA-1, eval, pickle or `shell=True`; logs contain ids only;
  - clipboard exclusion flags and a fix for a timer race;
  - lock closes dialogs and clears every page;
  - uncaught exceptions are logged;
  - an `assert` was replaced with an explicit check.
- [x] **Phase 8 — Integration**:
  - full suite green;
  - real `main.py` launch on Windows;
  - first launch → restart → wrong/right password → reveal → lock, run headless;
  - raw database file inspected: no plaintext, only Fernet tokens.
- [x] **Phase 9 — Documentation**: README (features, install, run, demo guide, real screenshots, structure), SECURITY.md, this file.

## Defects found and fixed during development

1. `cryptography` 51 implements Fernet in Rust, so the test that read the private key attributes was rewritten to re-derive the key instead.
2. The edit dialog cleared its fields before the caller could read them. The result is now captured at save time.
3. Stale dashboard widgets stayed visible after a refresh. They are now detached immediately.
4. Spin-box arrows were invisible under the stylesheet. They now use SVG assets.
5. The strength bar was empty for a score of 0. It now shows a red minimum segment.
6. An older clipboard timer could clear a newer copy early. Timers are now matched to the copy they were started for.

## Known limitations (accepted, documented in SECURITY.md)

- Python cannot guarantee memory erasure of secrets.
- SQLite metadata (row count, timestamps, ciphertext lengths) is visible.
- Fernet tokens are not bound to their row, so whole-token swaps are not detected.
- Clipboard protection is best effort against other programs running as the same user.
- Not implemented (outside the brief): export/backup, favicon fetching (no network by design), password breach check.

No critical or high-severity defects are known to be open.
