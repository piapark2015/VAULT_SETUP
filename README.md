"# VAULT_SETUP" 

## High-level steps & logic (as in `vault_setup.py`)

1. **Detect OS & set defaults**
   - Determine Windows vs Linux and set paths for config, keys, DB user, and DB name.

2. **Check/install PostgreSQL**
   - Verify `psql` exists; on Windows prompt for manual install, on Linux use `apt-get`.

3. **Vault database configuration**
   - Prompt for a `vault` PostgreSQL password and allow opting for a different database name if the default already exists.
   - Prompt for Vault address (default: `http://127.0.0.1:8200`).

4. **Create Vault DB + user**
   - Create `vault` user (if needed), create the database, and grant privileges.

5. **Check/install Vault**
   - Verify `vault` binary exists; on Windows, prompt download; on Linux, install via HashiCorp repo.

6. **Get Vault init config**
   - Prompt for unseal key shares/threshold (defaults to 1/1).
   - Optionally enable recovery keys; if yes, prompt for recovery shares/threshold.

7. **Write Vault config file**
   - Generate `vault-config.hcl` using PostgreSQL backend and configurable listener address.

8. **Start Vault server**
   - Launch `vault server -config=vault-config.hcl` in the background.

9. **Initialize Vault**
   - Run `vault operator init` with dynamic shares/thresholds and save **raw JSON output** to `vault_keys.txt`.

10. **Unseal Vault**
    - Run `vault operator unseal <key>` for each unseal key.

11. **Save keys**
    - Write human-readable root token + unseal/recovery keys to `vault_keys_readable.txt`.
    - JSON format already saved to `vault_keys.txt` during init.

## Output Files

After running `vault_setup.py`, the following files are generated:

- **`vault-config.hcl`** — Vault server configuration (PostgreSQL backend, listener address).
- **`vault_keys.txt`** — **Raw JSON output** from `vault operator init` (equivalent to piping output to `> vault-init.json`). Contains:
  - `root_token`
  - `unseal_keys_b64`
  - `recovery_keys_b64` (if recovery keys are enabled)
  - Other metadata
- **`vault_keys_readable.txt`** — Human-readable format with root token, unseal keys, and recovery keys (if enabled), plus notes and instructions.
- **Actual Vault server** — Running at the configured address (e.g., `http://127.0.0.1:8200`).

### Usage

Keep both key files in a **secure location** (e.g., password manager, encrypted drive, or secure backup system). The JSON format (`vault_keys.txt`) can be parsed programmatically, while the readable format (`vault_keys_readable.txt`) is useful for manual reference.



Detailed Setup/Flow from vault_setup.py (Updated with Configurable VAULT_ADDR & Recovery Keys)
1) Initialization (__init__)
Detect OS (Windows/Linux) using platform.system().lower().
Set default paths:
Vault config: vault-config.hcl
Keys file: vault_keys.txt
DB user: vault
DB name: vault
Vault address: http://127.0.0.1:8200
Initialize flags: postgres_installed, vault_installed, vault_process (for background process).
Set default key shares: key_shares=1, key_threshold=1, recovery_shares=0, recovery_threshold=0.
2) Helper Method: run_command(cmd, shell=False, capture_output=True, text=True, check=False)
Cross-platform command runner using subprocess.run().
Handles errors via subprocess.CalledProcessError.
3) PostgreSQL Check: check_postgresql_installed()
On Windows: Run where psql to check if psql is in PATH.
On Linux: Run psql --version.
Set self.postgres_installed = True if found; return boolean.
4) PostgreSQL Install: install_postgresql()
If Windows: Print instructions to download/install from postgresql.org; prompt user to press Enter after install; re-check.
If Linux: Run apt-get update, install postgresql postgresql-contrib, start/enable systemd service.
Set self.postgres_installed = True on success.
5) DB & Vault Config Prompt: get_db_config()
Prompt for PostgreSQL password for vault user (with confirmation).
Prompt for Vault address (default: http://127.0.0.1:8200); update self.vault_addr if provided.
Check if DB exists using database_exists(); if yes, prompt for new DB name.
Print summary of user, DB, address, password (masked).
6) DB Existence Check: database_exists()
Run psql command to query pg_database for the DB name.
Use PGPASSWORD env var; return True if DB exists.
7) Setup Vault DB: setup_vault_database()
Create vault user (ignore if exists).
Create DB owned by vault user.
Grant all privileges on DB to user.
Use PGPASSWORD env var for auth.
8) Vault Check: check_vault_installed()
Run vault --version.
Set self.vault_installed = True if successful.
9) Vault Install: install_vault()
If Windows: Print download instructions from vaultproject.io; prompt user to press Enter after install; re-check.
If Linux: Add HashiCorp apt repo, update, install vault.
Set self.vault_installed = True on success.
10) Vault Init Config Prompt: get_vault_init_config()
Prompt for unseal key shares (default 1).
Prompt for unseal key threshold (must be ≤ shares).
Ask if recovery keys are enabled (y/n).
If yes: prompt for recovery shares and threshold.
Print summary of shares/thresholds.
11) Create Vault Config: create_vault_config()
Write vault-config.hcl with PostgreSQL storage backend (using self.db_user, self.db_password, self.db_name).
Use configurable self.vault_addr for listener address (strips protocol).
Enable UI and disable TLS.
12) Start Vault Server: start_vault_server()
Launch vault server -config=vault-config.hcl in background using subprocess.Popen().
Wait 3 seconds for startup.
Store process in self.vault_process.
13) Initialize Vault: initialize_vault()
Set VAULT_ADDR env var to self.vault_addr.
Build init command with -key-shares, -key-threshold, and if recovery enabled: -recovery-shares, -recovery-threshold.
Run vault operator init -format=json.
Parse JSON output; return dict with root_token, unseal_keys_b64, and recovery_keys_b64 (if enabled).
14) Unseal Vault: unseal_vault(unseal_keys)
For each unseal key: run vault operator unseal <key>.
Print success message.
15) Save Keys: save_keys(init_data)
Write vault_keys.txt with root token, unseal keys, and recovery keys (if present).
Include timestamp and security notes (with recovery guidance if applicable).
16) Print Disaster Recovery: print_disaster_recovery_instructions()
Print PostgreSQL backup/restore commands (pg_dump, pg_restore).
Remind about keeping vault_keys.txt safe.
Include vault operator recover if recovery keys are configured.
17) Main Flow: run()
Print header.
Check/install PostgreSQL (prompt if not found).
Get DB & Vault config.
Setup DB.
Check/install Vault (prompt if not found).
Get Vault init config (shares/thresholds).
Create config.
Start server.
Initialize Vault.
Unseal Vault.
Save keys.
Print success message with config/keys files and Vault address.
Print disaster recovery guidance.
18) Script Entry: if __name__ == "__main__"
Instantiate VaultSetup() and call run().
Handle KeyboardInterrupt and general exceptions.


