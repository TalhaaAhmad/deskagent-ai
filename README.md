# DeskAgent

**Customer messages in. Confirmed bookings and orders out.**

DeskAgent is an AI chat assistant for an AC and home maintenance business. Customers write in Roman Urdu or English. The assistant works out what they need, checks real slots, stock and prices, and saves a booking, an order or both after the customer confirms.

This is a course project. The business, customers and prices are sample data.

It has two AI agents, both on Claude:

- **The customer's agent** leads the chat: advice, prices, bookings, orders, and moving or cancelling them.
- **The owner's agent** answers questions such as "Kal kaun free hai?" and prepares work for the owner to approve.

**Status:** the chat, Today, Assistant, Requests, Chats, the Catalogue list and sign-in work. Editing the catalogue, the Schedule and the backup form are not built yet.

## Example

> **Customer:** AC service karwani hai, aur naya remote bhi chahiye
>
> **DeskAgent:** asks for the area, AC type and remote model, offers free slots, checks stock and shows one total
>
> **Customer:** presses Confirm
>
> **DeskAgent:** saves the visit and the order under one reference number

## What makes it safe to use

| Safeguard | How it works |
|---|---|
| Real data only | Prices, stock and slots come from the database, never from the AI |
| Confirmation required | Nothing becomes final until the customer presses Confirm |
| No double booking | Slots and stock are checked again when the request is saved |
| Details checked | Quantities, dates and items are compared with what the customer wrote |
| Human handover | Dangerous, unclear or unusual requests go to a person |

## Planned stack

| Part | Technology |
|---|---|
| Frontend | Next.js, Tailwind CSS |
| Backend | Python, FastAPI |
| Database | PostgreSQL on Supabase, with SQLAlchemy and Alembic |
| AI | Claude, from Anthropic, with tool calling, behind one interface |
| Tests | pytest and a 50-conversation test set |
| Hosting | Runs on a laptop for the demo |

## Quick start

You need [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org), [pnpm](https://pnpm.io/installation) and [PostgreSQL](https://www.postgresql.org/download/). uv installs the right Python for you. No AI key is needed.

**1. The first time only,** create the databases on your computer. Skip this step if you use Supabase. Enter the password you chose when you installed PostgreSQL:

```bash
psql -U postgres -h 127.0.0.1 -f backend/setup.sql
```

On Windows, if `psql` isn't found, use its full path, such as `"C:\Program Files\PostgreSQL\18\bin\psql"`.

**2. To use the team's Supabase database,** copy `backend/.env.example` to `backend/.env` and follow the Supabase lines in it. Ask Talha for the address and password, and never send the password in a group chat or put it in Git. Skip this step to use the database on your own computer. The tests empty their database, so they use a separate one called `deskagent_test`; see Tests in `backend/AGENTS.md`.

**3. Every time,** start everything:

```bash
python dev.py
```

This installs the packages, creates `backend/.venv` and the settings files, updates the database tables, loads the sample data and starts both servers. Press Ctrl+C to stop.

**4. The first time only,** create your owner account. It asks for a password without showing it:

```bash
cd backend
uv run python -m app.db.add_owner
```

| Open | Address |
|---|---|
| Website | http://127.0.0.1:3000 |
| Owner dashboard | http://127.0.0.1:3000/owner |
| API list | http://127.0.0.1:8000/docs |

Without Python on your computer, run `uv run dev.py` instead.

### One part at a time

```bash
cd backend
uv sync
uv run alembic upgrade head
uv run python -m app.db.seed
uv run uvicorn app.main:app --reload --port 8000 --timeout-keep-alive 75
```

```bash
cd frontend
pnpm install
pnpm dev
```

### Tests

`evals/` holds 60 test conversations, and [docs/EVAL-RESULTS.md](docs/EVAL-RESULTS.md) shows how many Claude got right.

Run `uv run pytest` in `backend/`. Run `pnpm lint` and `pnpm test` in `frontend/`.

## Project documents

| File | Read it for |
|---|---|
| [SUNDAY-PLAN.md](SUNDAY-PLAN.md) | The current schedule, stack and what to cut first. Read this first |
| [PLANNER.md](PLANNER.md) | Design, tools, data, risks and limitations |
| [docs/API.md](docs/API.md) | Every endpoint, data shape and AI tool |
| [docs/DEPLOY.md](docs/DEPLOY.md) | Putting it online on AWS and Vercel, updated by every push to `main` |
| [docs/PRESENTATION.md](docs/PRESENTATION.md) | What runs where, how to change it, and answers for the presentation |
| [docs/design/](docs/design/README.md) | A picture and the source of every screen |
| [AGENTS.md](AGENTS.md) | Instructions for coding agents. Most folders have their own |
| [MILESTONES-AND-ISSUES.md](MILESTONES-AND-ISSUES.md) | Every task, its owner and its finish check |
| [ROLE-GUIDES.md](ROLE-GUIDES.md) | Who does what |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Git workflow and code rules |

## Test results

None yet. Real results go in `docs/EVAL-RESULTS.md` (`QA-06`), including failures.

## Team

| Name | Role |
|---|---|
| Talha Ahmad | AI, API routes and team lead |
| Isam Zia | Services and database |
| Ahmad Khan | Frontend and testing |

Each person's tasks are in [ROLE-GUIDES.md](ROLE-GUIDES.md).

## Credits and licence

The way these planning files are organised was inspired by the Shortlist hackathon project by Warisha and team.

Licence: not chosen yet. Decide in `SET-01`.
