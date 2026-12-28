# DeskAgent

**An AI receptionist for a small AC and home repair business.** Customers write in Roman Urdu, Urdu or English. DeskAgent finds a free time, checks the prices and the stock, and books the visit. The owner runs the day from a dashboard, with an AI assistant that asks before it changes anything.

**The live demo has ended.** The backend's server was closed on 28 December 2026, so the chat and the dashboard no longer answer online. Watch the walkthrough below, or [run it on your computer](#run-it-on-your-computer). This is a course project. The business, its prices and its customers are made up.

[![Play the 40-second walkthrough: One voice message, one booked visit](docs/images/walkthrough.jpg)](https://deskagent-ai.vercel.app/walkthrough.mp4)

**Press the picture to watch the walkthrough** (40 seconds, with sound). It is an animation of the app, from a customer's voice message to a technician being sent. The pictures below are from the real app.

| A misspelled address comes back corrected, to check | One tap books the visit | The owner's AI asks first |
|---|---|---|
| ![The customer typed "hose numbar 14 strat 6 hayatabad fase 3". The form shows House number 14, Street 6, Hayatabad Phase 3](docs/images/chat-check.png) | ![A confirmed booking with its time, number, address and total](docs/images/chat-booked.png) | ![The assistant shows what it would do under "Is this correct?", with the buttons Yes, do it and No](docs/images/owner-plan.png) |

## How it works

```mermaid
flowchart LR
  customer["Customer<br/>writes, or taps a card"] --> pick["Claude<br/>picks one of eight tools"]
  pick --> run["Our code<br/>runs it on the database"]
  run --> reply["Claude<br/>writes a reply and picks a card"]
  reply --> check["Our code<br/>checks the reply and fills the card"]
  check --> customer
```

- **The AI proposes.** It understands the message, asks for what is missing, and chooses what the customer sees next: free times, a form, a summary.
- **Code decides.** Every price, free time and stock count comes from the database. A reply with a price that no tool returned, or a false "confirmed", goes back to the AI.
- **People confirm.** The AI has no tool to confirm anything. The customer's button books, moves or cancels. The owner says yes before their AI changes anything.

Some messages never wait for the AI. A burning smell gets safety steps at once, and the chat goes to a person. Customers and the owner can also send voice messages and get voice messages back, once an [ElevenLabs](https://elevenlabs.io) key is set (see [docs/DEPLOY.md](docs/DEPLOY.md)). When the AI is down, customers still book with taps alone, on the page `/form`.

## Results

62 test conversations check what was saved in the end: the service, the time, the address, the total.

| The same app and rules, with | Passed | Cost of one conversation |
|---|---|---|
| A keyword bot, without AI | 21 of 62 | free |
| Claude Haiku 5.5, a small model | 57 of 62 | about 0.1 US cent |
| **Claude Opus 5.6, used here** | **61 of 62** | about 2 US cents |

One run each, on 26 December 2026. The Opus run had no made-up price and no false confirmation. [docs/EVAL-RESULTS.md](docs/EVAL-RESULTS.md) has every run, what failed, and what these numbers don't show.

## Run it on your computer

You need [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org), [pnpm](https://pnpm.io/installation) and [PostgreSQL](https://www.postgresql.org/download/). uv installs the right Python for you. You don't need an AI key: without one, the keyword bot answers.

**1. The first time only,** create the databases. It asks for the password you chose when you installed PostgreSQL:

```bash
psql -U postgres -h 127.0.0.1 -f backend/setup.sql
```

On Windows, if `psql` isn't found, use its full path, such as `"C:\Program Files\PostgreSQL\18\bin\psql"`.

**2. Start everything:**

```bash
python dev.py
```

It installs the packages, prepares the database with sample data, and starts both servers. The first start takes a few minutes. Press Ctrl+C to stop. Without Python on your computer, run `uv run dev.py`.

**3. The first time only,** create the owner's account for the dashboard. It asks for a password without showing it:

```bash
cd backend
uv run python -m app.db.add_owner
```

| Open | Address |
|---|---|
| The customers' chat | http://127.0.0.1:3000 |
| The owner's dashboard | http://127.0.0.1:3000/owner |
| Every endpoint | http://127.0.0.1:8000/docs |

**Without a key, write like this:** "AC service karwani hai", then tap a time, and fill in the form.

**With the real AI:** in `backend/.env`, set `AI_MODE=live` and put a key from the [Claude Console](https://platform.claude.com) in `LLM_API_KEY`. Then start again.

**With a database online,** such as Supabase: change `DATABASE_URL` in `backend/.env`. The comments there explain it.

## Tests

| What | Command | Run it in |
|---|---|---|
| The backend | `uv run pytest`, or `uv run pytest -n 3` to run three at a time | `backend/` |
| The website | `pnpm lint`, `pnpm test`, `pnpm build` | `frontend/` |
| The keyword bot's score, free | `uv run python ../evals/run_eval.py --ai mock` | `backend/` |
| The real AI's score, for about a dollar | `uv run python ../evals/run_eval.py` | `backend/` |

GitHub runs the first two on every pull request, together with a trial deployment.

## Built with

| Part | Technology |
|---|---|
| Website | Next.js, React and Tailwind CSS, on Vercel |
| Backend | Python, FastAPI, SQLAlchemy and Alembic, in Docker. It ran on AWS EC2 until 28 December 2026 |
| Database | PostgreSQL on Supabase |
| AI | Claude from Anthropic, with tool calling |
| Voice | ElevenLabs, from speech to text and from text to speech |
| Deployment | GitHub Actions. Every merge into `main` is tested, and the website goes online by itself. The backend did too, while its server ran |

## Where things are

| Folder | What it holds |
|---|---|
| `backend/app/agent/` | The two AIs: their rules, tools and checks |
| `backend/app/services/` | The business rules: prices, free times, stock, requests |
| `backend/app/routes/`, `backend/app/db/` | The API and the tables |
| `frontend/src/` | The chat and the dashboard |
| `evals/` | The test conversations and the script that scores them |
| `deploy/`, `.github/workflows/` | Tests and deployment |

| File | Read it for |
|---|---|
| [docs/API.md](docs/API.md) | Every endpoint, data shape and AI tool |
| [docs/DEPLOY.md](docs/DEPLOY.md) | Putting it online on AWS and Vercel |
| [docs/PRESENTATION.md](docs/PRESENTATION.md) | What runs where and why, with questions and answers |
| [docs/design/](docs/design/README.md) | The design of every screen |
| [AGENTS.md](AGENTS.md) | Instructions for coding agents. Most folders have their own |
| [PLANNER.md](PLANNER.md), [SUNDAY-PLAN.md](SUNDAY-PLAN.md), [MILESTONES-AND-ISSUES.md](MILESTONES-AND-ISSUES.md), [ROLE-GUIDES.md](ROLE-GUIDES.md), [CONTRIBUTING.md](CONTRIBUTING.md) | How the work was planned at the start. Some of it is out of date |

## Limits

- The customers in the tests are scripts, and mistakes found with them were then fixed. A new set would probably score a little lower.
- The warranty, return and delivery answers are examples. The owner can change them under **Catalogue**, **Answers**.
- It was made for one small server, and nobody gets an alert if it stops.
- Customers have to open a website. WhatsApp would be the next step.

## Team

| Name | Role |
|---|---|
| Talha Ahmad | AI, API routes and team lead |
| Isam Zia | Services and database |
| Ahmad Khan | Frontend and testing |

## Credits and licence

The way the planning files are organised was inspired by the Shortlist hackathon project by Warisha and team.

No licence has been chosen yet.
