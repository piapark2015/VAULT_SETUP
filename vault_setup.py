#!/usr/bin/env python3
"""
HashiCorp Vault Setup and Initialization Script
Designed for Windows/Linux systems with PostgreSQL backend
Handles: PostgreSQL setup, Vault config creation, initialization, unseal, and key storage

Usage:
- Windows: python vault_setup.py
- Linux: sudo python3 vault_setup.py

Script Flow:
1. Check/install PostgreSQL if needed
2. Setup Vault database and user
3. Check/install Vault if needed
4. Create Vault config file
5. Start Vault server
6. Initialize Vault
7. Unseal Vault
8. Save root token and unseal keys to file
"""

import subprocess
import sys
import os
import platform
import json
import time
from pathlib import Path
from getpass import getpass


class VaultSetup:
    def __init__(self):
        self.os_type = platform.system().lower()
        self.vault_config_path = "vault-config.hcl"
        self.keys_file = "vault_keys.txt"
        self.db_user = "vault"
        self.db_name = "vault"
        self.db_password = None
        self.vault_addr = "http://127.0.0.1:8200"
        self.vault_installed = False
        self.postgres_installed = False
        self.vault_process = None
        self.key_shares = 1
        self.key_threshold = 1
        self.recovery_shares = 0
        self.recovery_threshold = 0

    def run_command(self, cmd, shell=False, capture_output=True, text=True, check=False):
        """Cross-platform command runner"""
        try:
            result = subprocess.run(cmd, shell=shell, capture_output=capture_output, text=text, check=check)
            return result
        except subprocess.CalledProcessError as e:
            print(f"Command failed: {e}")
            return e

    def check_postgresql_installed(self):
        """Check if PostgreSQL is installed"""
        if self.os_type == "windows":
            # Check for psql in PATH
            result = self.run_command(["where", "psql"], check=False)
            if result.returncode == 0:
                print("✓ PostgreSQL client found")
                self.postgres_installed = True
                return True
            else:
                print("✗ PostgreSQL not found")
                return False
        else:
            # Linux check
            result = self.run_command(["psql", "--version"], check=False)
            if result.returncode == 0:
                print(f"✓ PostgreSQL installed: {result.stdout.strip()}")
                self.postgres_installed = True
                return True
            else:
                print("✗ PostgreSQL not installed")
                return False

    def install_postgresql(self):
        """Install PostgreSQL"""
        print("\n📦 Installing PostgreSQL...")
        if self.os_type == "windows":
            print("Please download and install PostgreSQL from https://www.postgresql.org/download/windows/")
            print("Include pgAdmin and command line tools in the installation.")
            input("Press Enter after installation is complete...")
            return self.check_postgresql_installed()
        else:
            # Linux installation
            try:
                self.run_command(["sudo", "apt-get", "update"], check=True)
                self.run_command(["sudo", "apt-get", "install", "-y", "postgresql", "postgresql-contrib"], check=True)
                self.run_command(["sudo", "systemctl", "start", "postgresql"], check=True)
                self.run_command(["sudo", "systemctl", "enable", "postgresql"], check=True)
                print("✓ PostgreSQL installed and started")
                self.postgres_installed = True
                return True
            except Exception as e:
                print(f"✗ Installation failed: {e}")
                return False

    def get_db_config(self):
        """Get database configuration"""
        print("\n⚙️  Vault Database Configuration")
        print("-" * 40)

        # Get password
        while True:
            self.db_password = getpass("Enter PostgreSQL password for vault user: ")
            if not self.db_password:
                print("✗ Password cannot be empty.")
                continue
            confirm = getpass("Confirm password: ")
            if self.db_password == confirm:
                break
            print("✗ Passwords do not match.")

        # Get Vault address
        vault_addr_input = input(f"Enter Vault address (default: {self.vault_addr}): ").strip()
        if vault_addr_input:
            self.vault_addr = vault_addr_input

        # Check if database exists
        if self.database_exists():
            print(f"⚠️  Database '{self.db_name}' already exists.")
            new_name = input("Enter new database name (or press Enter to use existing): ").strip()
            if new_name:
                self.db_name = new_name

        print(f"\n📝 Configuration:")
        print(f"  User: {self.db_user}")
        print(f"  Database: {self.db_name}")
        print(f"  Vault Address: {self.vault_addr}")
        print(f"  Password: {'*' * len(self.db_password)}")

    def get_vault_init_config(self):
        """Get Vault initialization configuration (shares/thresholds)"""
        print("\n🔑 Vault Initialization Configuration")
        print("-" * 40)

        # Get unseal key shares
        while True:
            try:
                shares_input = input(f"Enter number of unseal key shares (default: {self.key_shares}): ").strip()
                if not shares_input:
                    break
                shares = int(shares_input)
                if shares < 1:
                    print("✗ Must be at least 1.")
                    continue
                self.key_shares = shares
                break
            except ValueError:
                print("✗ Invalid number.")

        # Get unseal key threshold
        while True:
            try:
                threshold_input = input(f"Enter unseal key threshold (default: {self.key_threshold}): ").strip()
                if not threshold_input:
                    break
                threshold = int(threshold_input)
                if threshold < 1 or threshold > self.key_shares:
                    print(f"✗ Must be between 1 and {self.key_shares}.")
                    continue
                self.key_threshold = threshold
                break
            except ValueError:
                print("✗ Invalid number.")

        # Ask about recovery keys
        recovery = input("Enable recovery keys? (y/n, default: n): ").lower().strip()
        if recovery == 'y':
            # Get recovery shares
            while True:
                try:
                    rec_shares_input = input("Enter number of recovery key shares: ").strip()
                    if not rec_shares_input:
                        print("✗ Cannot be empty.")
                        continue
                    rec_shares = int(rec_shares_input)
                    if rec_shares < 1:
                        print("✗ Must be at least 1.")
                        continue
                    self.recovery_shares = rec_shares
                    break
                except ValueError:
                    print("✗ Invalid number.")

            # Get recovery threshold
            while True:
                try:
                    rec_threshold_input = input("Enter recovery key threshold: ").strip()
                    if not rec_threshold_input:
                        print("✗ Cannot be empty.")
                        continue
                    rec_threshold = int(rec_threshold_input)
                    if rec_threshold < 1 or rec_threshold > self.recovery_shares:
                        print(f"✗ Must be between 1 and {self.recovery_shares}.")
                        continue
                    self.recovery_threshold = rec_threshold
                    break
                except ValueError:
                    print("✗ Invalid number.")

        print(f"\n📝 Vault Init Config:")
        print(f"  Unseal Shares: {self.key_shares}")
        print(f"  Unseal Threshold: {self.key_threshold}")
        if self.recovery_shares > 0:
            print(f"  Recovery Shares: {self.recovery_shares}")
            print(f"  Recovery Threshold: {self.recovery_threshold}")
        else:
            print("  Recovery Keys: Disabled")

    def database_exists(self):
        """Check if database exists"""
        try:
            env = os.environ.copy()
            env['PGPASSWORD'] = self.db_password or "temp"
            cmd = ["psql", "-h", "localhost", "-U", "postgres", "-d", "postgres", "-t", "-c", f"SELECT 1 FROM pg_database WHERE datname = '{self.db_name}';"]
            result = self.run_command(cmd, env=env, check=False)
            return "1" in result.stdout
        except:
            return False

    def setup_vault_database(self):
        """Create Vault database and user"""
        print("\n🔧 Setting up Vault database...")
        try:
            env = os.environ.copy()
            env['PGPASSWORD'] = self.db_password

            # Create user if not exists
            cmd_user = ["psql", "-h", "localhost", "-U", "postgres", "-d", "postgres", "-c", f"CREATE USER {self.db_user} WITH PASSWORD '{self.db_password}';"]
            self.run_command(cmd_user, env=env, check=False)  # Ignore if user exists

            # Create database
            cmd_db = ["psql", "-h", "localhost", "-U", "postgres", "-d", "postgres", "-c", f"CREATE DATABASE {self.db_name} OWNER {self.db_user};"]
            self.run_command(cmd_db, env=env, check=True)

            # Grant privileges
            cmd_priv = ["psql", "-h", "localhost", "-U", "postgres", "-d", "postgres", "-c", f"GRANT ALL PRIVILEGES ON DATABASE {self.db_name} TO {self.db_user};"]
            self.run_command(cmd_priv, env=env, check=True)

            print("✓ Vault database setup complete")
            return True
        except Exception as e:
            print(f"✗ Database setup failed: {e}")
            return False

    def check_vault_installed(self):
        """Check if Vault is installed"""
        result = self.run_command(["vault", "--version"], check=False)
        if result.returncode == 0:
            print(f"✓ Vault installed: {result.stdout.strip()}")
            self.vault_installed = True
            return True
        else:
            print("✗ Vault not installed")
            return False

    def install_vault(self):
        """Install Vault"""
        print("\n📦 Installing HashiCorp Vault...")
        if self.os_type == "windows":
            print("Please download Vault from https://www.vaultproject.io/downloads")
            print("Extract to a directory in PATH or add to PATH.")
            input("Press Enter after installation is complete...")
            return self.check_vault_installed()
        else:
            # Linux installation (example for Ubuntu)
            try:
                self.run_command(["wget", "-O-", "https://apt.releases.hashicorp.com/gpg", "|", "sudo", "apt-key", "add", "-"], shell=True)
                self.run_command(["sudo", "apt-add-repository", '"deb [arch=amd64] https://apt.releases.hashicorp.com $(lsb_release -cs) main"'], shell=True)
                self.run_command(["sudo", "apt-get", "update"], check=True)
                self.run_command(["sudo", "apt-get", "install", "-y", "vault"], check=True)
                print("✓ Vault installed")
                self.vault_installed = True
                return True
            except Exception as e:
                print(f"✗ Installation failed: {e}")
                return False

    def create_vault_config(self):
        """Create Vault configuration file"""
        config_content = f'''storage "postgresql" {{
  connection_url = "postgresql://{self.db_user}:{self.db_password}@localhost:5432/{self.db_name}?sslmode=disable"
}}

listener "tcp" {{
  address     = "{self.vault_addr.replace('http://', '').replace('https://', '')}"
  tls_disable = 1
}}

ui = true
'''
        with open(self.vault_config_path, 'w') as f:
            f.write(config_content)
        print(f"✓ Vault config created: {self.vault_config_path}")

    def start_vault_server(self):
        """Start Vault server in background"""
        print("\n🚀 Starting Vault server...")
        try:
            if self.os_type == "windows":
                self.vault_process = subprocess.Popen(["vault", "server", "-config", self.vault_config_path])
            else:
                self.vault_process = subprocess.Popen(["vault", "server", "-config", self.vault_config_path])
            time.sleep(3)  # Wait for server to start
            print("✓ Vault server started")
            return True
        except Exception as e:
            print(f"✗ Failed to start Vault: {e}")
            return False

    def initialize_vault(self):
        """Initialize Vault"""
        print("\n🔐 Initializing Vault...")
        try:
            os.environ['VAULT_ADDR'] = self.vault_addr
            # Build init command with dynamic shares/thresholds
            cmd = ["vault", "operator", "init", "-key-shares={}".format(self.key_shares), "-key-threshold={}".format(self.key_threshold), "-format=json"]
            
            # Add recovery shares/threshold if enabled
            if self.recovery_shares > 0:
                cmd.append("-recovery-shares={}".format(self.recovery_shares))
                cmd.append("-recovery-threshold={}".format(self.recovery_threshold))
            
            result = self.run_command(cmd, check=True)
            init_data = json.loads(result.stdout)
            
            # Save raw JSON to vault_keys.txt
            with open(self.keys_file, 'w') as f:
                json.dump(init_data, f, indent=2)
            print(f"✓ Vault initialized. JSON output saved to: {self.keys_file}")
            
            return init_data
        except Exception as e:
            print(f"✗ Initialization failed: {e}")
            return None

    def unseal_vault(self, unseal_keys):
        """Unseal Vault"""
        print("\n🔓 Unsealing Vault...")
        try:
            for key in unseal_keys:
                self.run_command(["vault", "operator", "unseal", key], check=True)
            print("✓ Vault unsealed")
            return True
        except Exception as e:
            print(f"✗ Unseal failed: {e}")
            return False

    def save_keys(self, init_data):
        """Save human-readable version of keys to separate file"""
        readable_file = "vault_keys_readable.txt"
        keys_content = f'''# Vault Initialization Keys (DO NOT SHARE)
# Generated on {time.strftime("%Y-%m-%d %H:%M:%S")}
# Vault Address: {self.vault_addr}

# Root Token:
{init_data['root_token']}

# Unseal Keys ({len(init_data['unseal_keys_b64'])} total):
'''
        for i, key in enumerate(init_data['unseal_keys_b64'], 1):
            keys_content += f"key {i}: {key}\n"

        if 'recovery_keys_b64' in init_data:
            keys_content += f"\n# Recovery Keys ({len(init_data['recovery_keys_b64'])} total):\n"
            for i, key in enumerate(init_data['recovery_keys_b64'], 1):
                keys_content += f"recovery key {i}: {key}\n"

        keys_content += '''
# Notes:
# - If Vault becomes sealed, run `vault operator unseal <key>` for each key.
'''
        if 'recovery_keys_b64' in init_data:
            keys_content += '# - If you lose unseal keys, use `vault operator recover <recovery_key>`.\n'
        keys_content += '''# - Keep this file secure and do not share.
# - See vault_keys.txt for JSON format.
'''

        with open(readable_file, 'w') as f:
            f.write(keys_content)
        print(f"✓ Human-readable keys saved to: {readable_file}")

    def print_disaster_recovery_instructions(self):
        """Print disaster recovery backup/restore commands and guidance."""
        print("\n" + "=" * 50)
        print("Disaster Recovery: Backup + Restore (PostgreSQL backend)")
        print("=" * 50)
        print("\n1) Backup the Vault PostgreSQL database (store this file securely):")
        print("   # Linux/macOS")
        print("   PGPASSWORD=<postgres_password> pg_dump -h localhost -U postgres -Fc -f vault_db_backup.dump {}".format(self.db_name))
        print("   # Windows (PowerShell)")
        print("   $env:PGPASSWORD='<postgres_password>'; pg_dump -h localhost -U postgres -Fc -f vault_db_backup.dump {}".format(self.db_name))
        print("")
        print("2) Restore the Vault PostgreSQL database from backup:")
        print("   # Stop Vault before restoring")
        print("   # If the database already exists, you can drop it first:")
        print("   dropdb -h localhost -U postgres {}".format(self.db_name))
        print("   createdb -h localhost -U postgres {}".format(self.db_name))
        print("   pg_restore -h localhost -U postgres -d {} -v vault_db_backup.dump".format(self.db_name))
        print("")
        print("3) Vault metadata (root token + unseal keys):")
        print(f"   JSON format stored in: {self.keys_file}")
        print("   Human-readable format stored in: vault_keys_readable.txt")
        print("   Keep these files safe; without these values Vault cannot be unsealed.")
        print("")
        print("4) Unseal Vault after restore or restart:")
        print("   vault operator unseal <key>")
        print("")
        print("5) If you lose the unseal keys and cannot restore, you must restore from a Vault backup and/or rebuild from your last consistent state.")

    def run(self):
        """Main execution flow"""
        print("=" * 50)
        print("HashiCorp Vault Setup and Initialization Script")
        print("=" * 50)

        # Check PostgreSQL
        if not self.check_postgresql_installed():
            install = input("Install PostgreSQL? (y/n): ").lower()
            if install == 'y':
                if not self.install_postgresql():
                    sys.exit(1)
            else:
                sys.exit(0)

        # Get DB config
        self.get_db_config()

        # Setup database
        if not self.setup_vault_database():
            sys.exit(1)

        # Check Vault
        if not self.check_vault_installed():
            install = input("Install Vault? (y/n): ").lower()
            if install == 'y':
                if not self.install_vault():
                    sys.exit(1)
            else:
                sys.exit(0)

        # Get Vault init config
        self.get_vault_init_config()

        # Start server
        if not self.start_vault_server():
            sys.exit(1)

        # Initialize
        init_data = self.initialize_vault()
        if not init_data:
            sys.exit(1)

        # Unseal
        if not self.unseal_vault(init_data['unseal_keys_b64']):
            sys.exit(1)

        # Save keys
        self.save_keys(init_data)

        print("\n" + "=" * 50)
        print("✓ Vault setup completed successfully!")
        print("=" * 50)
        print(f"Config file: {self.vault_config_path}")
        print(f"Keys (JSON): {self.keys_file}")
        print("Keys (readable): vault_keys_readable.txt")
        print(f"Vault is running at: {self.vault_addr}")

        # Disaster recovery guidance
        self.print_disaster_recovery_instructions()


if __name__ == "__main__":
    try:
        setup = VaultSetup()
        setup.run()
    except KeyboardInterrupt:
        print("\n\n✗ Script interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        sys.exit(1)