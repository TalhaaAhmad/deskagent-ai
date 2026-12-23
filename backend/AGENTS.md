# Backend

FastAPI and PostgreSQL, on Python 3.13, with SQLAlchemy and Alembic. It runs at `http://127.0.0.1:8000`, and `/docs` lists every endpoint that is built.

## How a request travels

```
routes/      checks the input, calls one service, returns its result
  services/  applies the business rules, reads and writes the database
    db/      opens the connection, holds the table models
agent/       calls the same services, through tools
```

A route holds no business rules. A service knows nothing about HTTP, except that it may raise `ApiError`.

## Shared files

| File | Use it for |
|---|---|
| `app/config.py` | Every setting. Never read `os.environ` anywhere else |
| `app/errors.py` | `raise ApiError("slot_taken", "Ye waqt abhi book ho gaya hai.")`. The code picks the HTTP status |
| `app/schemas.py` | The response shapes from `docs/API.md` |
| `app/times.py` | `to_api()` before returning a time |
| `migrations/` | Changes to the tables. See `app/db/AGENTS.md` |

## Rules

- Money is a whole number of rupees. Never use a float.
- Times are datetimes with an offset in Python and the database, and text with `+05:00` in the API.
- IDs are whole numbers. JSON field names use `snake_case`.
- Use SQLAlchemy queries. Never build SQL by joining text.
- Put changes that belong together inside `with transaction(db):`. Add `lock=True` for bookings and stock.
- Tests use the `deskagent_test` database, and empty it every time.
