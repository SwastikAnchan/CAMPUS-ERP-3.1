"""Back up the configured CampusERP database before applying the examination upgrade."""
from datetime import datetime
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess

from sqlalchemy import inspect
from app.db.database import engine
from app.db.init_db import init_db


def backup():
    url = engine.url
    prefix = Path("backups") / datetime.now().strftime("campus-before-exams-%Y%m%d-%H%M%S-%f")
    prefix.parent.mkdir(exist_ok=True)
    if url.get_backend_name() == "sqlite":
        path = prefix.with_suffix(".db")
        with sqlite3.connect(url.database) as source, sqlite3.connect(path) as destination:
            source.backup(destination)
    else:
        utility = shutil.which("mysqldump")
        if not utility and os.name == "nt":
            candidate = Path(os.environ["ProgramFiles"]) / "MySQL/MySQL Server 8.4/bin/mysqldump.exe"
            if candidate.is_file():
                utility = str(candidate)
        if not utility:
            raise SystemExit("Install MySQL client utilities and put mysqldump on PATH. Migration stopped.")
        path = prefix.with_suffix(".sql")
        temporary = prefix.with_suffix(".partial")
        command = [utility, "--single-transaction", "--no-tablespaces", "--set-gtid-purged=OFF",
                   "--hex-blob", "--default-character-set=utf8mb4", "--host", url.host or "localhost",
                   "--port", str(url.port or 3306), "--user", url.username, url.database]
        with temporary.open("xb") as output:
            subprocess.run(command, stdout=output, env={**os.environ, "MYSQL_PWD": url.password or ""}, check=True)
        if not temporary.stat().st_size:
            raise SystemExit("Backup was empty. Migration stopped.")
        temporary.rename(path)
    print("Backup saved to", path.resolve())


if __name__ == "__main__":
    if inspect(engine).has_table("users"):
        backup()
    init_db()
    print("Examination schema and historical scores are ready.")

