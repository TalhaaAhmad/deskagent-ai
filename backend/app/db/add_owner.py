"""Create an owner account, or change its password: uv run python -m app.db.add_owner

It asks for the password without showing it. The database keeps only a hash.
"""

import re
import sys
from getpass import getpass

from sqlalchemy.orm import Session

from app.db.connection import engine
from app.errors import ApiError
from app.services import accounts


def main() -> None:
    name = input("Your name: ").strip()
    email = input("Your email: ").strip()
    if not name or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        sys.exit("Write a name and a full email address.")
    password = getpass(f"Password, at least {accounts.MIN_PASSWORD} characters (nothing shows while you type): ")
    if getpass("The same password again: ") != password:
        sys.exit("The two passwords are different. Nothing was saved.")
    try:
        with Session(engine) as db:
            is_new = accounts.save_account(db, name, email, password)
    except ApiError as problem:
        sys.exit(f"{problem.message} Nothing was saved.")
    print("The account is ready." if is_new else "The password is changed.", "Sign in at http://127.0.0.1:3000/login")


if __name__ == "__main__":
    main()
