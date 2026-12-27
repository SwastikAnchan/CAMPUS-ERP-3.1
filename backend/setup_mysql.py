"""Provision local MySQL databases and a CampusERP .env using a MySQL administrator account."""
import argparse
import getpass
from pathlib import Path
from secrets import token_hex

import pymysql


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3306)
    parser.add_argument("--admin", default="root")
    args = parser.parse_args()
    if Path(".env").exists():
        raise SystemExit("This folder already has a .env file. Keep it or rename it before initial setup.")
    admin_password = getpass.getpass("MySQL administrator password: ")
    username = "campus_local_" + token_hex(4)
    password = token_hex(24)
    connection = pymysql.connect(host=args.host, port=args.port, user=args.admin, password=admin_password,
                                 charset="utf8mb4", autocommit=True)
    with connection:
        with connection.cursor() as cursor:
            for database in ("campus_erp", "campus_erp_test"):
                cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_as_ci")
            cursor.execute(f"CREATE USER '{username}'@'127.0.0.1' IDENTIFIED BY %s", (password,))
            for database in ("campus_erp", "campus_erp_test"):
                cursor.execute(f"GRANT ALL ON `{database}`.* TO '{username}'@'127.0.0.1'")
    url = f"mysql+pymysql://{username}:{password}@{args.host}:{args.port}/campus_erp?charset=utf8mb4"
    Path(".env").write_text(
        f"APP_ENV=development\nDATABASE_URL={url}\nSECRET_KEY={token_hex(32)}\nEMAIL_TRANSPORT=console\n",
        encoding="utf-8",
    )
    print("Created the application and test databases and saved backend/.env.")


if __name__ == "__main__":
    main()
