# SafeVault — Gestionnaire de mots de passe sécurisé

SafeVault is a local, offline desktop password manager for Windows 11. Its interface is in French. Each sensitive field is encrypted with Fernet under a key derived from a single master password with PBKDF2-HMAC-SHA256 (600,000 iterations). The app has no network or cloud features.

> SafeVault is a learning/portfolio project. It follows standard practices but has not been independently audited. Read [SECURITY.md](SECURITY.md) for the threat model and limitations.

## Features

- **First-time setup**: create a master password (minimum 12 characters) with confirmation and a live strength meter. The app refuses to overwrite an existing vault.
- **Unlock screen**: a show/hide toggle, a clear error on a wrong password, and an increasing wait after repeated failures (2 s, 4 s, … up to 60 s). Nothing from the vault is visible before unlock.
- **Dashboard**: total account count, weak-password count, the 5 most recently added accounts, quick search and quick add.
- **Mes mots de passe**: a searchable list (site, URL, username) with letter avatars, since the app makes no network calls to fetch site icons. Passwords are hidden by default and revealed per row on request. Each row has copy-username, copy-password, view/edit and delete (with confirmation).
- **Add / edit dialog**: site name, URL, username, password with built-in generator and strength meter, and notes. Input is validated with French messages.
- **Password generator**: uses the `secrets` module. Settings: length 8–128, upper/lowercase letters, digits, symbols, and an option to exclude ambiguous characters. At least one character from each selected group is guaranteed.
- **Strength checker**: a heuristic that looks at length, character variety, common words, repeated characters and keyboard/alphabet sequences, with French feedback.
- **Locking**: manual (button or `Ctrl+L`), on close, and after a configurable period of inactivity (1–60 min, default 5). Locking closes open dialogs and clears every page.
- **Clipboard**: copied passwords are cleared after a configurable delay (5–120 s, default 20). They are flagged so Windows clipboard history (Win+V) and cloud clipboard skip them.
- **Security settings**: auto-lock delay, clipboard delay, master password change (re-encrypts everything with a new salt in one transaction), and vault information.

## Technology stack

- Python 3.11+ (developed on 3.12)
- PySide6 (Qt 6) for the GUI
- SQLite
- `cryptography` (PBKDF2HMAC, Fernet)
- pytest
- the standard `logging` module

## Installation (Windows)

```powershell
# Python 3.11+ is required (e.g. winget install Python.Python.3.12)
cd SafeVault
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Running

```powershell
.venv\Scripts\python main.py
```

The vault is stored at `%LOCALAPPDATA%\SafeVault\safevault.db` and the log at `%LOCALAPPDATA%\SafeVault\safevault.log`. They are deliberately kept outside the project folder so that OneDrive or Git never syncs them.

## Tests

```powershell
.venv\Scripts\python -m pytest -q
```

There are 64 tests. Each one uses a temporary database and fake credentials. The GUI tests run headless on Qt's `offscreen` platform.

| File | Covers |
|---|---|
| `test_key_derivation.py` | random salts, deterministic derivation, Fernet key format, different salts/passwords give different keys, weak parameter rejection |
| `test_encryption.py` | round-trip, random IV, wrong key, tampered or garbage ciphertext, verification token |
| `test_database.py` | schema, no re-initialisation, CRUD, SQL injection stored as data, transaction rollback, settings |
| `test_authentication.py` | setup validation, correct/wrong password, retry back-off, master password and key never on disk, lock behaviour, restart with existing vault |
| `test_credentials.py` | encrypted-at-rest check on the raw file (also after update/delete), validation, search, locking removes access, no secrets in logs, master password change |
| `test_services.py` | generator groups/length/randomness/validation, strength heuristic, settings bounds |
| `test_ui_smoke.py` | first launch → restart → wrong/right password → reveal → lock clears UI; clipboard clearing; auto-lock |

## Demonstration guide

1. Delete `%LOCALAPPDATA%\SafeVault\safevault.db` if you want a fresh start, then run `python main.py`.
2. **Setup**: type a short password to see the validation errors, then a strong one. Watch the strength meter, then click **Créer mon coffre**.
3. **Add accounts**: click **+ Ajouter un compte**. Use the generate button (↻) next to the password field, then save. Add a second account with a weak password such as `azerty123`. The dashboard counts it under *Mots de passe faibles*.
4. **List**: open *Mes mots de passe*, search by name, URL or username, reveal a password with the eye icon, then copy it. After the configured delay (20 s by default) the clipboard is empty.
5. **Edit / delete**: double-click a row (or use the pencil icon) to edit. Use the bin icon to delete, which asks for confirmation.
6. **Generator**: change the length and character groups. Untick every group to see the validation message.
7. **Lock**: click **Verrouiller**. The app returns to the unlock screen and the data is cleared from the UI. Enter a wrong password a few times to see the increasing wait.
8. **Auto-lock**: set *Verrouillage auto.* to 1 min in *Paramètres*, then leave the app idle.
9. **Restart**: close and relaunch the app. It opens on the unlock screen and the data is still there.
10. **At-rest proof**: open the `.db` file with any SQLite browser. The `credentials` table contains only `gAAAA…` Fernet tokens.

## Screenshots

Real captures of the application, made with fictitious demo data:

| | |
|---|---|
| ![Configuration](docs/screenshots/1_setup.png) | ![Déverrouillage](docs/screenshots/2_login.png) |
| ![Tableau de bord](docs/screenshots/3_dashboard.png) | ![Mes mots de passe](docs/screenshots/4_passwords.png) |
| ![Générateur](docs/screenshots/5_generator.png) | ![Paramètres](docs/screenshots/6_settings.png) |
| ![Modifier un compte](docs/screenshots/7_dialog.png) | |

## Project structure

```
SafeVault/
├── main.py                     entry point
├── app/
│   ├── config.py               constants (KDF params, defaults), paths, logging setup
│   └── application.py          composition root (DB → services → UI)
├── security/                   no UI or DB dependencies
│   ├── key_derivation.py       salt generation, PBKDF2-HMAC-SHA256
│   ├── encryption.py           VaultCipher (Fernet) + DecryptionError
│   ├── vault_auth.py           verification token create/verify
│   └── password_generator.py   secrets-based generator
├── database/
│   ├── models.py               VaultConfig, EncryptedCredential, Credential
│   └── db_manager.py           schema, parameterized queries, transactions
├── services/
│   ├── vault_service.py        create/unlock/lock, key lifetime, back-off, master pw change
│   ├── credential_service.py   CRUD, validation, in-memory search
│   ├── password_strength.py    heuristic evaluation (French feedback)
│   └── settings_service.py     auto-lock / clipboard delays
├── ui/                         PySide6 only: no SQL, no crypto
│   ├── styles.py, widgets.py, assets/
│   ├── setup_window.py, login_window.py, main_window.py
│   ├── dashboard.py, passwords_widget.py, password_dialog.py
│   └── generator_widget.py, settings_widget.py
├── tests/                      pytest suite
└── docs/screenshots/
```

The suggested `data/` folder was replaced by `%LOCALAPPDATA%\SafeVault` because this project lives in a OneDrive folder (see SECURITY.md §6).

The UI talks only to services, and services talk to `database/` and `security/`. No SQL or cryptographic call is made from `ui/`.
