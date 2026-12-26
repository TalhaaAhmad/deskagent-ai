# Agent: the two AIs, their tools and safety checks

The customer's AI is described first. The owner's AI is at the end. Both use `kit.py` and `loop.py`.

This folder turns a customer's message into a reply. The AI leads the conversation: it decides what to ask, which tools to use, and what the customer sees next. Code checks everything it does.

## What happens to each message

1. `danger.py` checks the text in code. Danger skips the AI, sends a fixed safety message and hands the chat over.
2. Whatever the customer taps is saved in code first. The AI hears about it under `JUST HAPPENED` and goes on from there. Only + and -, **Badlein** and **Team** need no words, so they never wait for the AI.
3. `loop.py` lets the AI use its tools, up to `MAX_STEPS`, until it calls `reply_to_customer`.
4. `checks.py` refuses a draft with details the customer never wrote, and a reply with a price no tool returned, or a false "confirmed", "cancelled" or "moved". The AI gets two more tries.
5. The AI chooses what to show: times, the summary, a change, a form or suggestions. Code checks that it exists. Before the summary, code shows the filled-in details form until the customer has checked it.
6. The reply, the state and the tool log are saved together.

## Files

| File | Holds |
|---|---|
| `chat.py` | `reply(...)`: everything that happens to one customer message |
| `kit.py` | What an agent is made of: its tools, its way to reply, and the check of that reply |
| `loop.py` | `answer(...)`: the AI's steps, and the check of its reply. Raises `TooManySteps`, which hands the chat over |
| `tools.py` | The tools, their descriptions, and what the customer reads while one runs |
| `prompts.py` | Three parts: the rules, the catalogue, and what is true in this chat now |
| `danger.py` | `is_danger(text)` and the fixed safety message |
| `checks.py` | Compares the draft with what the customer wrote, and the reply with what really happened |

## Tools

Each returns `{"ok": true, "data": ...}` or `{"ok": false, "error": {"code", "message"}}`. The contract is `docs/API.md`, section 9.

| Tool | Input | `data` |
|---|---|---|
| `create_draft` | The whole draft: `customer`, `booking`, `order_items` | A Draft, including `missing`. Also `free_times` when only the time is missing, or when the time isn't free |
| `check_slots` | `service_id`, `area`, `date` | Up to four working days with every free start time |
| `quote` | `service_ids`, `order_items` | Each price, and the exact `total`. Saves nothing |
| `search_help` | `query` | The closest approved answers: payment, warranty, delivery, and safe checks at home for a fault |
| `find_requests` | `phone`, `name`, `reference`, all optional | The requests of this chat. For any other, the phone must match, **and** the name or the reference |
| `propose_change` | `reference`, `phone`, `type`, `new_start_at` | A Change to show the customer |
| `hand_to_person` | `reason`, `summary` | `state`. The team reads the summary |
| `reply_to_customer` | `text`, `show`, `suggestions` | Ends the turn. `show` is `nothing`, `times`, `summary`, `details_form` or `change` |

To add a tool, write an `Input` class and a function, add both to `TOOLS`, and add its words to `STEPS`. The class's docstring and fields are all the AI knows about it.

## The owner's AI

It knows the whole business, and prepares whatever the owner asks for as a **plan**: steps that wait for the owner's yes.

| File | Holds |
|---|---|
| `owner.py` | Its rules, one turn of the conversation, and `prepare(...)` for a chat that waits |
| `owner_tools.py` | Its tools: many to look things up, and one to prepare a plan |
| `steps.py` | The steps for requests, technicians, hours, services, products and answers |
| `customer_steps.py` | The steps that reach a customer: `message`, `offer`, `book` and `give_back` |
| `plan.py` | Trying a plan out, and carrying it out after the yes |

**How a plan works**

1. The AI calls `prepare_plan` with the steps. A step holds what the AI chose, such as a request and a name.
2. `plan.try_out` runs every step for real in one transaction, looks at the result, and undoes it. So an impossible step is an error the AI can read, and a later step sees what an earlier one did.
3. The owner sees each step with its facts, which come from the database and not from the AI, and is asked whether it is correct.
4. After the yes, `plan.carry_out` runs the same steps again. If a fact is different by then, nothing is saved and the owner checks again. Otherwise all of it is saved together.

**To add a step**, write a `Step` class with a `do` name, its fields and `run(db)`. Use the same service function as the dashboard's button, and return `shown(...)` with every fact the owner should check. Add it to `AnyStep` in `plan.py`, and test it in `tests/test_plans.py`.

**Rules**

- No tool saves anything. Only `POST /api/owner/assistant/approve` carries out a plan.
- What a step shows comes from the database, so a customer's message can't disguise it.
- For a waiting chat the next step is prepared without asking the owner, by `prepare(...)`. Then only an offer or a message to that same customer is allowed, at the usual price. A customer's words could otherwise ask for anything.
- An `offer` puts a draft into the customer's chat. The customer's button books it, or a clear yes that `phrases.is_yes` finds in code. After any change by the customer only the button counts.
- The server doesn't keep the conversation. The browser sends it along, with what happened to each plan and which page is open.
- Today and tomorrow are read before the first step, because most questions are about them.
- An approved plan in the conversation says what was true then. When the owner asks for the same thing again, the AI looks it up again, and code refuses an answer that starts with "Done".
- Score it with `evals/run_owner_eval.py` after every change of its rules.

## Keep it fast

Every step of the AI takes one to two seconds, so save steps, not tokens:

- Return what the AI will need next. `create_draft` brings the free times when only the time is missing.
- The rules and the catalogue come first and stay the same, so Claude caches them. Put anything about one chat in the last part.
- `create_draft` and `hand_to_person` may go in the same step as the reply. Lookups may not, because the AI must read them first.

## Rules

- **Never add a confirm tool.** Never add a price, discount or total to a tool's input.
- The server passes `conversation_id`. It is never one of the AI's arguments.
- A tool checks its own input and returns an error the AI can read. It never trusts the AI's values.
- "kal" and "parson" can mean past or future. Show the full date and let the customer check it.
- If two items match, ask which one. Don't pick.
- The AI corrects misspelled words in an address, and `services/addresses.py` does the same for the common ones, also in the form. Neither may change a number or a name.
- Typing "haan" or "confirm" doesn't confirm. Ask the customer to press the button. The one exception is an offer from the owner, and code handles it before the AI.
- A prompt change needs evaluation results from before and after.
