# Milestones and issues

Each row is one GitHub issue, one branch and one pull request.

The schedule and stack are in [SUNDAY-PLAN.md](SUNDAY-PLAN.md). Where the two files differ, follow that one.

**Owners:** Talha (AI, API routes and team lead), Isam (services and database), Ahmad (frontend and testing).
**Two owners:** Isam writes the service and Talha writes its routes, in separate pull requests.
**Size:** S = small, M = medium, L = large. Split an L before starting it.

A milestone is finished when its finish test passes, not when a date arrives.

## M0 Setup

**Finish test:** everyone can run the app in mock mode and merge a pull request.

| Code | Task | Owner | Size | Needs | Done when |
|---|---|---|---|---|---|
| SET-01 | Create the repo, protect `main`, choose a licence, add these files | Talha | S | - | Everyone has access and `main` needs a reviewed pull request |
| SET-02 | Backend, frontend and database start with one command | Isam | M | SET-01 | A teammate follows the README on a clean laptop and it runs |
| SET-03 | One LLM interface with live and mock versions | Talha | M | SET-02 | The same test passes in mock mode and with a real key |
| SET-04 | Run tests on every pull request | Talha | S | SET-02 | A failing test blocks merging |
| SET-05 | Write sample services, products, prices, areas and local names | Ahmad | M | - | 10 services and 20 products are listed and agreed by the team |
| SET-06 | Agree the API shapes and write them in `docs/API.md` | Talha | M | SET-02 | Isam and Ahmad have approved the file |

## M1 Data and rules

**Finish test:** two people cannot book the same slot or buy the last item twice.

| Code | Task | Owner | Size | Needs | Done when |
|---|---|---|---|---|---|
| DB-01 | Create all tables and constraints | Isam | M | SET-02 | A clean database builds from migrations |
| DB-02 | Load sample catalogue, technicians and slots | Isam | S | DB-01, SET-05 | One command loads the data and can be run twice safely |
| BE-01 | Catalogue search and prices | Isam | M | DB-02 | Local names and small spelling mistakes find the right item |
| BE-02 | Free-slot search | Isam | M | DB-02 | Results respect skill, area, duration, hours and existing visits |
| BE-03 | Stock check and stock reduction | Isam | S | DB-02 | Stock never goes below zero |
| BE-04 | Drafts, confirmation and saving in one transaction | Isam | L | BE-02, BE-03 | Unconfirmed drafts cannot be saved and a repeat gives the same request |
| FE-01 | Customer chat screen using mock replies | Ahmad | M | SET-06 | It works on a phone and on a laptop |
| QA-01 | Tests for simultaneous bookings and orders | Isam | M | BE-04 | Only one of two simultaneous requests succeeds |

## M2 Booking chat

**Finish test:** a Roman Urdu message becomes a correct saved booking.

| Code | Task | Owner | Size | Needs | Done when |
|---|---|---|---|---|---|
| BE-05 | Chat API, saved messages and rate limits | Isam, Talha | M | DB-01, SET-06 | A chat survives a refresh and too many messages are refused |
| AI-01 | Tool-calling loop with logs and a step limit | Talha | L | SET-03, BE-01 | Every tool call is logged and the loop always stops |
| AI-02 | Booking conversation in Roman Urdu and English | Talha | L | AI-01, BE-04, BE-05 | It asks only for missing details and creates a correct draft |
| AI-03 | Check quantities, dates and items against the chat | Talha | M | AI-02 | A wrong detail causes one retry, then a question |
| AI-04 | Danger check and handover | Talha | M | AI-01 | Danger messages skip the AI and pause the chat |
| FE-02 | Slot buttons, summary and Confirm button | Ahmad | M | FE-01, BE-04, BE-05 | Confirm applies only to the summary on screen |
| QA-02 | Evaluation script and 15 booking conversations | Ahmad | L | AI-02 | One command prints results and lists every failure |

## M3 Orders and combined requests

**Finish test:** one chat books an AC service and orders a remote.

| Code | Task | Owner | Size | Needs | Done when |
|---|---|---|---|---|---|
| AI-05 | Order conversation | Talha | M | AI-03, BE-03 | It asks about size or model when needed and the total is correct |
| AI-06 | Booking and order in one request | Talha | M | AI-05 | Both parts share a reference, or neither is saved |
| BE-06 | Find, reschedule and cancel rules | Isam | M | BE-04 | Phone and reference must match; cancelling frees the slot and stock |
| AI-07 | Reschedule and cancel conversation | Talha | M | BE-06, AI-02 | The change is shown and confirmed before saving |
| AI-08 | Answers from the approved FAQ list | Talha | S | AI-01 | A question outside the list is not guessed |
| QA-03 | 12 order and 8 combined conversations, plus 5 changes if `AI-07` is built | Ahmad | L | QA-02, AI-06 | They all run in the evaluation script |

## M4 Owner dashboard

**Finish test:** the owner can run a full day without opening the database.

| Code | Task | Owner | Size | Needs | Done when |
|---|---|---|---|---|---|
| BE-07 | Login and roles | Isam, Talha | M | DB-01 | Every owner API refuses visitors who are not signed in |
| BE-08 | Owner APIs for requests, catalogue, schedule and chats | Isam, Talha | L | BE-07, BE-04 | Each screen has the data it needs and each API has a test |
| BE-09 | Daily counts | Isam | S | BE-08 | Counts match the database |
| FE-03 | Login and Today screens | Ahmad | M | BE-08 | Visits, new orders and waiting chats are visible at once |
| FE-04 | Requests screen with technician assignment | Ahmad | L | BE-08 | The owner can search, edit and assign without double booking |
| FE-05 | Conversations screen with takeover | Ahmad | M | BE-08, AI-04 | The AI stays silent while a person is handling the chat |
| FE-06 | Catalogue screen | Ahmad | M | BE-08 | A price change appears in the next chat |
| FE-07 | Schedule, technicians and FAQ screen | Ahmad | M | BE-08 | A blocked date disappears from chat slots |

## M5 Testing and demo

**Finish test:** the pass marks are met and the full demo works on the live site. Add no new features here.

| Code | Task | Owner | Size | Needs | Done when |
|---|---|---|---|---|---|
| QA-04 | 5 unclear and 5 danger or attack conversations | Ahmad | M | QA-03 | The test set is complete: 50 conversations, or 45 without changes |
| AI-09 | Fix the worst failures, one change at a time | Talha | L | QA-04 | Pass marks are met, or misses are explained in writing |
| BE-10 | Booking form API that works without the AI | Isam, Talha | S | BE-04 | It saves a request with the AI switched off |
| FE-08 | Fallback booking form | Ahmad | S | BE-10 | It appears automatically when the AI is unavailable |
| QA-05 | Phone, laptop and odd-input testing | Ahmad | M | FE-04, FE-05 | Every bug has an issue with steps to repeat it |
| SEC-01 | Security and privacy check | Talha | M | BE-08 | Keys, access, rate limits, logs and data deletion are checked |
| DEP-01 | Deploy with backups | Isam | M | SEC-01 | The live site works and a backup has been restored once |
| QA-06 | Publish test results | Ahmad | S | AI-09 | `docs/EVAL-RESULTS.md` matches the real output |

## Critical path

`SET-02` → `DB-01` → `DB-02` → `BE-02` → `BE-04` → `AI-02` → `AI-03` → `AI-05` → `AI-06` → `QA-03` → `QA-04` → `AI-09` → `QA-06`

If one of these is stuck, help with it before starting anything else.

## Labels

`backend` `frontend` `ai` `database` `qa` `docs` `security` `deploy` `bug` `later`
