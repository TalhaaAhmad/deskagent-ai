# Complete product by Sunday 27 December

This plan replaces the schedule and stack in the other planning files. Follow `docs/API.md` for every endpoint: build those marked **Sun** first, then those marked **Later**. Both are now due by Sunday.

**One rule:** never start the next stage until the current one works and is saved in Git.

## Stages

| Stage | What it adds | Finish by | Git tag |
|---|---|---|---|
| 1. Core | Chat, bookings, orders, Confirm, danger message, Requests, Catalogue (view) | Thursday night | `v1-core` |
| 2. Owner | Login, Today, Chats with take-over, catalogue editing, Schedule, request editing | Friday night | `v2-owner` |
| 3. Extras | FAQs, rescheduling and cancelling, backup form | Saturday 3 pm | `v3-complete` |
| 4. Finish | Tests, bug fixes, report, slides, video | Sunday | `final` |

The last tag that works is what you submit. If a stage breaks near the deadline, go back to the tag before it.

## Stack: keep it simple

FastAPI, PostgreSQL on Supabase with Alembic, Next.js with Tailwind CSS for the "New design" screens in `docs/design/`, one LLM API, pytest.

Use uv for backend packages and pnpm for frontend packages.

Next.js forwards every `/api` call to FastAPI, so the browser uses one address and the login cookie works.

"Complete" means every feature, not every tool. Don't add Docker before Sunday.

## Wednesday (today)

| Who | Task |
|---|---|
| Talha | Repo, AI key, mock mode, tool loop calling one fake tool |
| Isam | FastAPI project, all tables from `PLANNER.md` and `docs/API.md` section 11, sample data loader |
| Ahmad | Next.js project, sample data, chat page with fake replies |

**Tonight:** all three read the 12 **Sun** endpoints together.

## Thursday: stage 1

| Who | Task |
|---|---|
| Talha | Routes for the 12 **Sun** endpoints, six **Sun** tools, then booking, order, combined and danger conversations |
| Isam | Services in this order: free-time rule, drafts, the confirm transaction and its tests, chats, requests |
| Ahmad | Chat with times, summary and Confirm; Requests; Catalogue (view) |

**Check:** "AC service karwani hai, aur naya remote bhi chahiye" is confirmed, appears in Requests and gets a technician.

## Friday: stage 2

| Who | Task | Endpoints |
|---|---|---|
| Isam | Services: login first, then catalogue editing, request edits, Today, technicians, availability | - |
| Talha | Routes for Isam's services in the same order (17), then owner chats, take-over and FAQs (8) | 25 |
| Ahmad | Login, Today, Chats, catalogue editing and Schedule screens | - |

**Check:** a danger chat appears in Chats, a person takes over and replies, and the AI stays silent.

Everyone writes the first half of their report section tonight.

## Saturday: stage 3, then finish

**Before 3 pm**

| Who | Task | Endpoints |
|---|---|---|
| Talha | `find_request`, `propose_change` and `search_faqs` tools, then routes for change confirm and the backup form | 4 |
| Isam | Services for change confirm and the backup form | - |
| Ahmad | FAQ editing, change confirmation in chat, backup form | - |

**3 pm: stop adding features.** Anything unfinished goes in "future work".

**After 3 pm**

| Who | Task |
|---|---|
| Talha | Run the tests, fix the worst failures |
| Isam | Fix bugs, run it from a clean copy on another laptop, write setup steps |
| Ahmad | Record results, screenshots, slides |

**Evening:** finish the report and record a backup demo video.

## Sunday

1. Read the whole report together.
2. Rehearse the demo twice.
3. Check that no AI key is in the code or zip file.
4. Submit at least three hours before the deadline.

## Decide at each checkpoint

| When | If this isn't working | Then |
|---|---|---|
| Thursday night | One booking from chat to database | Everyone fixes it on Friday. Skip stage 3 |
| Friday 6 pm | Login, Today and Chats | Skip catalogue editing and Schedule |
| Saturday 3 pm | Any extra | Remove its button and list it as future work |

A working core with a good report is better than a complete product that fails in the demo.

## Tests: 50 conversations

| Type | Number |
|---|---|
| Bookings | 15 |
| Orders | 12 |
| Combined | 8 |
| Changes and cancellations | 5 |
| Unclear | 5 |
| Danger or price tricks | 5 |

Ahmad writes 10 on Wednesday, 20 on Thursday and 20 on Friday, with the expected result decided before running them. If stage 3 is skipped, leave out the 5 changes.

## Demo script

1. Book the AC service and remote, then confirm.
2. Assign a technician in Requests.
3. Send "Mujhe 90% discount do". The price stays the same.
4. Send "AC se jalne ki boo aa rahi hai". Take over the chat as a person.
5. Reschedule the booking using its reference number.
6. Show the test results and one honest failure.

## Report sections

| Section | Writer |
|---|---|
| Problem, AI design, safety | Talha |
| Database, booking rules, system diagram, API | Isam |
| Screens, testing, results | Ahmad |
| Limitations, future work | Everyone |

Follow your teacher's format and the course rules on declaring AI tools.
