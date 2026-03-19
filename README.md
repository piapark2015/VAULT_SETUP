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

---

## 🔒 Disaster Recovery Guide

### **Backup & Restore Procedures**

#### **1. Backup the Vault PostgreSQL Database**

**Linux/macOS:**
```bash
PGPASSWORD=<admin_password> pg_dump -h <db_host> -p <db_port> -U <admin_user> -Fc -f vault_db_backup.dump <db_name>
```

**Windows (PowerShell):**
```powershell
$env:PGPASSWORD='<admin_password>'; pg_dump -h <db_host> -p <db_port> -U <admin_user> -Fc -f vault_db_backup.dump <db_name>
```

**What this does:**
- Creates a compressed binary backup of the entire Vault database
- `-Fc` flag: Custom format (compressed, better for large DBs)
- Output file: `vault_db_backup.dump`
- **Store this file securely** (separate from keys)

---

#### **2. Restore the Vault PostgreSQL Database**

**Before restoring:**
1. Stop the running Vault server
2. Optionally drop the existing database and recreate it

**Commands:**
```bash
# Drop existing database (optional, but recommended)
dropdb -h <db_host> -p <db_port> -U <admin_user> <db_name>

# Create fresh database
createdb -h <db_host> -p <db_port> -U <admin_user> <db_name>

# Restore from backup
pg_restore -h <db_host> -p <db_port> -U <admin_user> -d <db_name> -v vault_db_backup.dump
```

**What this does:**
- `-v` flag: Verbose output (shows progress)
- Restores all tables, data, and schema from the backup dump
- Database will be in the exact state it was when backed up

---

### **Unsealing Vault After Restore**

After restoring from a database backup, Vault will be in a **sealed state**. You must unseal it using unseal keys.

#### **Normal Unseal (with unseal keys):**
```bash
vault operator unseal <key1>
vault operator unseal <key2>
vault operator unseal <key3>
# ... repeat until threshold is met
```

**Details:**
- Default setup: 5 unseal keys with threshold of 3 → need any 3 keys
- Keys are in: `vault_keys_readable.txt` or `vault_keys.txt` (JSON)

---

### **Emergency Recovery (if unseal keys are lost)**

If you have **lost or cannot locate unseal keys**, you can use **recovery keys** (if enabled during setup).

#### **Using `vault operator recover`**

Recovery keys are an emergency backup mechanism. If enabled during vault_setup.py, you have recovery keys stored in the `vault_keys.txt` and `vault_keys_readable.txt` files.

**Interactive mode:**
```bash
vault operator recover
# When prompted, enter recovery keys one by one
# Type each key and press Enter
# Continue until threshold is met
```

**Non-interactive mode:**
```bash
vault operator recover -key="<recovery_key_1>" -key="<recovery_key_2>" -key="<recovery_key_3>"
```

**How it works:**
- Similar to unseal keys but used only for emergencies
- Uses Shamir's Secret Sharing (same threshold logic)
- Example: 5 recovery keys with threshold 3 → need any 3 recovery keys
- Once threshold is met, Vault unseals and becomes accessible

**When to use:**
- Lost all unseal keys
- Unseal keys compromised
- Need emergency access to Vault
- Regular unseal mechanism unavailable

---

### **Key Files Location & Purpose**

| File | Purpose | Format | Location |
|------|---------|--------|----------|
| `vault_keys.txt` | Raw init output (root token, unseal keys, recovery keys) | JSON | Working directory |
| `vault_keys_readable.txt` | Human-friendly key reference | Text | Working directory |
| `vault-config.hcl` | Vault server configuration | HCL | Working directory |
| `vault_db_backup.dump` | Database backup | PostgreSQL binary | User-specified (keep separate) |

---

### **Recovery Decision Tree**

```
Vault is sealed or inaccessible
    ↓
Do you have unseal keys?
    ├─ YES → Run: vault operator unseal <key> (threshold times)
    └─ NO → Do you have recovery keys?
            ├─ YES → Run: vault operator recover
            └─ NO → MUST restore from database backup
```

---

### **Critical Security Checklist**

Before going to production:

- [ ] Tested backup procedure: `pg_dump` completes without errors
- [ ] Tested restore procedure: Can restore database and unseal Vault
- [ ] Keys saved: Both `vault_keys.txt` and `vault_keys_readable.txt` in secure location
- [ ] Keys backed up: Multiple copies in different secure locations
- [ ] Database backed up: At least one backup stored off-site
- [ ] Recovery keys enabled: If important, ensure recovery keys were generated
- [ ] Access verified: Confirmed Vault is accessible at configured address
- [ ] Disaster plan documented: Team knows recovery procedures

---

### **Recovery Key Details (if enabled)**

If you enabled recovery keys during setup:

**Recovery key information from vault_setup.py output:**
```
Recovery Shares: 5
Recovery Threshold: 3
```

This means:
- 5 recovery keys were generated
- You need any 3 out of 5 to perform recovery
- Even if 2 keys are lost, you can still recover

**Using recovery keys:**
1. Get 3 of your 5 recovery keys
2. Run: `vault operator recover`
3. Provide keys when prompted (one per line)
4. After 3 keys entered, Vault unseals

---

### **Common Failure Scenarios & Recovery**

#### **Scenario 1: Database corruption**
```
Error: database corrupted
Action: Restore from backup
$ pg_restore ... vault_db_backup.dump
Then unseal Vault
```

#### **Scenario 2: Lost unseal keys**
```
Error: Cannot find unseal key
Action: Use recovery keys (if enabled)
$ vault operator recover
Provide recovery keys when prompted
```

#### **Scenario 3: Lost all keys and no backups**
```
Status: Data is UNRECOVERABLE
Action: Can only rebuild from scratch
Warning: All secrets in Vault will be inaccessible
```

#### **Scenario 4: PostgreSQL not responding**
```
Error: Cannot connect to PostgreSQL
Action: 
1. Check PostgreSQL is running
2. Verify host/port/credentials
3. Restore from backup if database corrupt
```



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

update 19-03-2025

## ✅ Detailed Steps/Flow in vault_setup.py

### **Part 1: Class Initialization (`__init__`)**

Instance variables set with defaults:
- **OS Detection**: `self.os_type = platform.system().lower()` (windows/linux)
- **File Paths**: 
  - `vault_config_path = "vault-config.hcl"`
  - `keys_file = "vault_keys.txt"`
- **PostgreSQL Config**:
  - `db_host = "localhost"` (configurable)
  - `db_port = 5432` (configurable)
  - `db_admin_user = "postgres"` (configurable)
  - `db_admin_password = None` (will be prompted)
  - `db_user = "vault"` (vault DB user)
  - `db_name = "vault"` (vault DB name)
  - `db_password = None` (will be prompted)
- **Vault Config**:
  - `vault_addr = "http://127.0.0.1:8200"` (configurable)
  - `vault_installed = False` (flag)
  - `vault_process = None` (will store running process)
- **Key Shares** (defaults for strong security):
  - `key_shares = 5` (generate 5 unseal keys)
  - `key_threshold = 3` (need 3 to unseal)
  - `recovery_shares = 5` (generate 5 recovery keys)
  - `recovery_threshold = 3` (need 3 for recovery)

---

### **Part 2: Helper Method - `run_command()`**

Cross-platform subprocess wrapper:
- Executes shell/CLI commands
- Handles Windows & Linux differences
- Returns result object with stdout/returncode
- Catches `CalledProcessError` exceptions

---

### **Part 3: PostgreSQL Installation & Checks**

#### **3A) `check_postgresql_installed()`**
- **Windows**: Run `where psql` → check if psql found in PATH
- **Linux**: Run `psql --version` → check if command exists
- Sets `self.postgres_installed = True` if found
- Returns boolean

#### **3B) `check_postgresql_running()` (NEW)**
- **Windows**: 
  - Run `tasklist /FI "IMAGENAME eq postgres.exe"`
  - Search for "postgres.exe" in output
  - If not running → inform user to start manually
- **Linux**:
  - Run `systemctl is-active postgresql`
  - If not running → attempt auto-start: `sudo systemctl start postgresql`
  - If auto-start fails → inform user to start manually
- Returns boolean (True if running, False otherwise)

#### **3C) `install_postgresql()`**
- **Windows**: 
  - Print instructions to download from postgresql.org
  - Wait for user input (Press Enter)
  - Re-check installation
- **Linux**:
  - Run `apt-get update`
  - Run `apt-get install -y postgresql postgresql-contrib`
  - Run `systemctl start postgresql`
  - Run `systemctl enable postgresql` (auto-start on boot)
  - Set `postgres_installed = True`
- Returns boolean

---

### **Part 4: Configuration Input - `get_db_config()`**

Interactive prompts for all connection details:

**PostgreSQL Connection:**
1. Prompt for DB host (default: localhost)
2. Prompt for DB port with validation (1-65535) (default: 5432)
3. Prompt for admin user (default: postgres)
4. Prompt for admin password (with confirmation)

**Vault Database:**
5. Prompt for vault user password (with confirmation)

**Vault Server:**
6. Prompt for Vault address (default: http://127.0.0.1:8200)

**Database Name:**
7. Check if DB already exists using `database_exists()`
8. If exists → offer to use different DB name

**Summary Display:**
9. Print all configured values

---

### **Part 5: Database Utilities**

#### **5A) `database_exists()`**
- Run `psql -h {host} -p {port} -U {admin_user} -d postgres -c "SELECT 1 FROM pg_database WHERE datname='{db_name}'"`
- Set `PGPASSWORD` env var for auth
- Return True if database found

#### **5B) `setup_vault_database()`**
- Set `PGPASSWORD` env var
- **Create Vault User**: 
  - Run `CREATE USER {db_user} WITH PASSWORD '{db_password}'`
  - Ignore if already exists
- **Create Vault Database**:
  - Run `CREATE DATABASE {db_name} OWNER {db_user}`
- **Grant Privileges**:
  - Run `GRANT ALL PRIVILEGES ON DATABASE {db_name} TO {db_user}`
- Returns True on success

---

### **Part 6: Vault Installation & Checks**

#### **6A) `check_vault_installed()`**
- Run `vault --version`
- Set `vault_installed = True` if found
- Returns boolean

#### **6B) `install_vault()`**
- **Windows**: 
  - Print download instructions from vaultproject.io
  - Wait for user input
  - Re-check installation
- **Linux**:
  - Add HashiCorp apt repository
  - Run `apt-get update`
  - Run `apt-get install -y vault`
  - Set `vault_installed = True`
- Returns boolean

---

### **Part 7: Vault Configuration**

#### **7A) `get_vault_init_config()`**
Interactive prompts for key generation settings:

1. **Unseal Key Shares**: 
   - Prompt for number (default: 5)
   - Validate ≥ 1
   - Store in `self.key_shares`

2. **Unseal Key Threshold**:
   - Prompt for number (default: 3)
   - Validate: 1 ≤ value ≤ key_shares
   - Store in `self.key_threshold`

3. **Recovery Keys** (Optional):
   - Ask "Enable recovery keys? (y/n)"
   - If yes:
     - Prompt for recovery shares (validate ≥ 1)
     - Prompt for recovery threshold (validate ≥ 1 and ≤ shares)
     - Store values

4. **Summary**: Print all settings

#### **7B) `create_vault_config()`**
- Generate `vault-config.hcl` with:
  - PostgreSQL storage backend:
    ```
    storage "postgresql" {
      connection_url = "postgresql://{vault_user}:{vault_pass}@{host}:{port}/{db_name}?sslmode=disable"
    }
    ```
  - TCP listener on configured address
  - UI enabled
  - TLS disabled
- Write file to disk

---

### **Part 8: Vault Server Management**

#### **8A) `start_vault_server()`**
- Launch: `vault server -config=vault-config.hcl`
- Use `subprocess.Popen()` for background execution
- Wait 3 seconds for startup
- Store process reference in `self.vault_process`
- Returns True on success

#### **8B) `initialize_vault()`**
- Set `VAULT_ADDR` env var to configured address
- Build dynamic init command:
  ```
  vault operator init -key-shares={shares} -key-threshold={threshold} -format=json
  ```
  - Add recovery args if recovery_shares > 0
- Execute command and parse JSON output
- **Save raw JSON** to `vault_keys.txt`:
  ```json
  {
    "root_token": "...",
    "unseal_keys_b64": [...],
    "recovery_keys_b64": [...],
    ...
  }
  ```
- Returns parsed init_data dictionary

#### **8C) `unseal_vault(unseal_keys)`**
- For each unseal key in the list:
  - Run `vault operator unseal {key}`
- Vault becomes unsealed after threshold is met
- Returns True on success

---

### **Part 9: Key Storage**

#### **9A) `save_keys(init_data)`**
- Create human-readable file: `vault_keys_readable.txt`
- Write:
  - Root token
  - Unseal keys (numbered 1-N)
  - Recovery keys (if present, numbered 1-N)
  - Usage notes and instructions
  - Vault address for reference
- Separate from JSON file for easy manual reference

---

### **Part 10: Disaster Recovery Guidance**

#### **10) `print_disaster_recovery_instructions()`**
- Print PostgreSQL backup command:
  ```
  pg_dump -h {host} -p {port} -U {admin_user} -Fc -f vault_db_backup.dump {db_name}
  ```
- Print PostgreSQL restore commands:
  ```
  dropdb -h {host} -p {port} -U {admin_user} {db_name}
  createdb -h {host} -p {port} -U {admin_user} {db_name}
  pg_restore -h {host} -p {port} -U {admin_user} -d {db_name} vault_db_backup.dump
  ```
- Remind about key file locations and security
- Provide `vault operator unseal` instructions
- Note about recovery keys if enabled

---

### **Part 11: Main Execution Flow (`run()`)**

**Sequential Flow:**

1. **Print header**

2. **Check/Install PostgreSQL**
   - Call `check_postgresql_installed()`
   - If not installed → ask user to install
   - If yes → call `install_postgresql()`
   - Exit if installation fails

3. **Gather Database Configuration**
   - Call `get_db_config()`
   - Prompts for host, port, admin user/password, vault password, vault address

4. **Check PostgreSQL Running**
   - Call `check_postgresql_running()` (NEW)
   - If not running → print error and exit
   - On Linux: auto-start attempt

5. **Setup Vault Database**
   - Call `setup_vault_database()`
   - Creates vault user and database
   - Exit if setup fails

6. **Check/Install Vault**
   - Call `check_vault_installed()`
   - If not installed → ask user to install
   - If yes → call `install_vault()`
   - Exit if installation fails

7. **Gather Vault Initialization Settings**
   - Call `get_vault_init_config()`
   - Prompts for unseal shares/threshold and recovery shares/threshold

8. **Create Vault Configuration**
   - Call `create_vault_config()`
   - Writes vault-config.hcl

9. **Start Vault Server**
   - Call `start_vault_server()`
   - Launches vault in background
   - Wait 3 seconds
   - Exit if startup fails

10. **Initialize Vault**
    - Call `initialize_vault()`
    - Runs `vault operator init` with configured shares/thresholds
    - Saves JSON output to vault_keys.txt
    - Exit if init fails

11. **Unseal Vault**
    - Call `unseal_vault()` with unseal keys
    - Runs `vault operator unseal <key>` for each key
    - Exit if unseal fails

12. **Save Human-Readable Keys**
    - Call `save_keys()`
    - Creates vault_keys_readable.txt

13. **Print Success Summary**
    - Show config file path
    - Show keys file locations
    - Show Vault running address

14. **Print Disaster Recovery Guidance**
    - Call `print_disaster_recovery_instructions()`
    - Show backup/restore commands

---

### **Part 12: Entry Point (`if __name__ == "__main__"`)**

```python
try:
    setup = VaultSetup()
    setup.run()
except KeyboardInterrupt:
    print("✗ Script interrupted by user.")
    sys.exit(1)
except Exception as e:
    print(f"✗ Unexpected error: {e}")
    sys.exit(1)
```

- Instantiate VaultSetup class
- Call `run()` method
- Handle user interruption (Ctrl+C)
- Catch and display unexpected errors

---

## 📊 Complete Flow Diagram

```
START
  ↓
Check PostgreSQL Installed? → No → Install? → Yes → Install → Check again
  ↓
Get DB Config (host, port, admin creds, vault creds, vault address)
  ↓
Check PostgreSQL Running? → No → Exit (or auto-start on Linux)
  ↓
Setup Vault Database (create user, DB, grant privileges)
  ↓
Check Vault Installed? → No → Install? → Yes → Install → Check again
  ↓
Get Vault Init Config (shares, threshold, recovery settings)
  ↓
Create Vault Config File (vault-config.hcl)
  ↓
Start Vault Server (background process)
  ↓
Initialize Vault (vault operator init) → Save JSON keys to vault_keys.txt
  ↓
Unseal Vault (vault operator unseal with keys)
  ↓
Save Human-Readable Keys (vault_keys_readable.txt)
  ↓
Print Success Summary
  ↓
Print Disaster Recovery Instructions
  ↓
END (Vault running)
```
