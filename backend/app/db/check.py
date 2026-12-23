"""Explain a database problem in plain words: uv run python -m app.db.check"""

import sys

from sqlalchemy.exc import OperationalError

from app.db.connection import engine

SUPABASE = """
1. In backend/.env, put your database password between the quotes in DATABASE_PASSWORD.
   It is the password chosen when the Supabase project was created. If nobody knows it,
   open the project, then Connect, and use "Reset database password".
2. Check that the project isn't paused at https://supabase.com/dashboard
"""

LOCAL = """
1. Start PostgreSQL if it isn't running.
2. The first time only, create the database. Run this in the main folder and enter
   the password you chose when you installed PostgreSQL:

     psql -U postgres -h 127.0.0.1 -f backend/setup.sql

3. If your PostgreSQL uses another port or password, change DATABASE_URL in backend/.env
"""

if __name__ == "__main__":
    try:
        engine.connect().close()
    except OperationalError as problem:
        steps = SUPABASE if engine.url.host.endswith(".supabase.com") else LOCAL
        address = engine.url.render_as_string(hide_password=True)
        sys.exit(f"\nCan't open the database at {address}\n{steps}\nPostgreSQL said: {problem.orig}\n")
    print(f"Connected to {engine.url.host}")
