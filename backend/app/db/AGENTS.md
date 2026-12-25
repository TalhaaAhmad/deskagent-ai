# Database

PostgreSQL, with SQLAlchemy models and Alembic migrations.

`DATABASE_URL` in `backend/.env` decides which database the app uses: the team's **Supabase** project, or one on your own computer. The tests empty their database, so they always use a separate one. See Tests in `backend/AGENTS.md`.

| File | Holds |
|---|---|
| `models.py` | Every table, as a Python class |
| `connection.py` | `get_db` for routes, and `transaction(db)` for changes that belong together |
| `sample_data.json` | Sample services, products, technicians, hours and answers. Ahmad edits this |
| `seed.py` | Loads the sample data. Safe to run twice |
| `check.py` | Explains a connection problem in plain words |
| `../../migrations/versions/` | One file for each change to the tables |

## Commands, run in `backend/`

| Job | Command |
|---|---|
| Update your tables | `uv run alembic upgrade head` |
| Load the sample data | `uv run python -m app.db.seed` |
| Create an owner account, or change its password | `uv run python -m app.db.add_owner` |
| Make a migration | `uv run alembic revision --autogenerate --rev-id 0003 -m "add x"` |
| Undo the last migration | `uv run alembic downgrade -1` |
| Test the connection | `uv run python -m app.db.check` |

## Tables

| Table | Holds |
|---|---|
| `customers` | Name, phone, area, address. Empty until the customer gives them |
| `services`, `products` | The catalogue |
| `technicians`, `availability` | Who works, and when. `blocked` is time off |
| `conversations`, `messages` | Chats. `state` is what the customer's screen shows. `status` is who is handling it |
| `requests` | Drafts and requests |
| `bookings`, `order_items` | The visit and the products in a request, with the prices charged |
| `changes` | A new time or a cancellation waiting for Confirm |
| `tool_logs` | Every tool call the AI made |
| `faqs`, `users` | Approved answers, and owner accounts |

## Reading and saving

```python
service = db.get(Service, 1)
active = db.scalars(select(Service).where(Service.active).order_by(Service.id)).all()

with transaction(db):             # saves everything, or nothing
    db.add(Product(name="AC filter", price=800, stock=14))

with transaction(db, lock=True):  # confirm, assign, move or cancel a request
    ...                           # read slots, stock and prices again in here
```

## Rules

- **Use `lock=True` to confirm, assign, move or cancel a request.** Only one of these runs at a time, so two customers can't get the same slot or the last item. Read slots, stock and prices **after** the lock.
- Reading outside a transaction takes one trip to the database, because the engine uses autocommit. So never save outside `transaction(db)`. One single `INSERT` or `UPDATE` is the only exception.
- Never call the AI or any slow service inside a transaction, and never put one transaction inside another.
- `bookings_no_overlap` stops one technician having two visits at once. If it fails, raise `technician_busy`.
- **Set `technician_id` to `None` when a visit is cancelled.** Otherwise it still blocks that time.
- `requests.status` is the only status of a request. Bookings and items don't have their own.
- Times are Python datetimes with an offset. `datetime.now()` without a time zone is always a bug.
- `messages.response` keeps the JSON reply to a customer's message, so sending the same `client_message_id` again returns the same reply.
- Never store a chat token or password as plain text. Store a hash.

## Supabase

We use Supabase only as a PostgreSQL server. The app connects through the session pooler on port 5432.

- **Everyone shares one database.** Your changes to the data and tables appear for the whole team at once.
- Try a new migration on your own computer first. Run it on Supabase only after it is merged, because `python dev.py` fails for anyone who doesn't have the file.
- **Never use Supabase's API keys, web API or client library**, in the backend or the browser. All data goes through FastAPI, where the rules are.
- Every table has row level security on and no policies, so that web API can read nothing. A test checks this.
- Never edit tables in the Supabase website. Use a migration.
- The free plan allows few connections, so keep the small pool in `connection.py`.

## Changing a table

1. Edit `models.py`.
2. Make a migration, using the next number for `--rev-id`.
3. **Read the new file.** Alembic misses some things, such as renames, extensions and changed CHECK rules.
4. For a new table, add `op.execute("ALTER TABLE x ENABLE ROW LEVEL SECURITY")`.
5. Run `uv run alembic upgrade head`, then `uv run pytest`. A test fails if the models and migrations differ.
6. Update section 11 of `docs/API.md`, and tell the team to run `python dev.py` again.

Never edit a migration that is already on `main`. Add a new one. If two people made the same number, the second to merge renames theirs and sets `down_revision` to the other one.
