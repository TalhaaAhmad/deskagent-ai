# Role guides

## Team

| Owner | Name | GitHub username |
|---|---|---|
| AI (also leads the team) | Talha Ahmad | _add username_ |
| Backend | Isam Zia | _add username_ |
| Frontend and testing | Ahmad Khan | _add username_ |

The work is split by task size, so the three loads are close to equal.

## Everyone

1. Work on one issue at a time.
2. Open small pull requests and review others' within one working day.
3. Stuck for 30 minutes? Ask, and include the exact error.
4. Write decisions in `docs/DECISIONS.md`: date, decision, reason.
5. Use only made-up customer details in code, tests and screenshots.
6. Learn enough about the other two parts to explain them in the presentation.

## Talha: AI and team lead

**Your job:** the assistant understands customers and never makes things up. You also lead the team and merge approved work.

**You own:** `backend/app/agent/`, `backend/app/llm/`, scope decisions.

**Core issues:** SET-01, SET-03, SET-04, AI-01, AI-02, AI-03, AI-04, AI-05, AI-06, AI-09, SEC-01

**Do last:** AI-07, AI-08

**While you wait for the database:** build the tool loop against mock tools (`SET-03`, `AI-01`).

## Isam: backend

**Your job:** bookings, orders, prices and stock are always correct.

**You own:** `backend/app/services/`, `backend/app/db/`, `docs/API.md`, hosting.

**Core issues:** SET-02, SET-06, DB-01, DB-02, BE-01, BE-02, BE-03, BE-04, QA-01, BE-05, BE-07, BE-08, DEP-01

**Do last:** BE-06, BE-09, BE-10

**Watch out for:** `BE-04` holds up most of the project. Start it early and split it. Ask Talha to review `QA-01`, because you are testing your own code.

## Ahmad: frontend and testing

**Your job:** the screens are easy to use, and you can prove with numbers how well the assistant works.

**You own:** `frontend/`, `evals/`, `README.md`, `docs/EVAL-RESULTS.md`.

**Core issues:** SET-05, FE-01, FE-02, QA-02, QA-03, FE-03, FE-04, FE-05, FE-06, FE-07, QA-04, QA-05, QA-06

**Do last:** FE-08

**While you wait for the APIs:** build screens with mock data and write the test conversations.

**Watch out for:** write the expected answer before seeing what the AI says. Whoever tunes the prompt (Talha) should not write these.

## Who reviews whom

| Work by | Reviewed by |
|---|---|
| Talha | Isam |
| Isam | Talha |
| Ahmad | Talha for test conversations, Isam for screens |

If someone is stuck or away, the reviewer takes over their next critical-path issue.
