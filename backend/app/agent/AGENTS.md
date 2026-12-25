# Agent: the AI's tools and safety checks

This folder turns a customer's message into a reply. The AI leads the conversation: it decides what to ask, which tools to use, and what the customer sees next. Code checks everything it does.

## What happens to each message

1. `danger.py` checks the text in code. Danger skips the AI, sends a fixed safety message and hands the chat over.
2. Whatever the customer taps is saved in code first. The AI hears about it under `JUST HAPPENED` and goes on from there. Only + and -, **Badlein** and **Team** need no words, so they never wait for the AI.
3. `loop.py` lets the AI use its tools, up to `MAX_STEPS`, until it calls `reply_to_customer`.
4. `checks.py` refuses a draft with details the customer never wrote, and a reply with a price no tool returned, or a false "confirmed", "cancelled" or "moved". The AI gets two more tries.
5. The AI chooses what to show: times, the summary, a change, a form or suggestions. Code checks that it exists.
6. The reply, the state and the tool log are saved together.

## Files

| File | Holds |
|---|---|
| `chat.py` | `reply(...)`: everything that happens to one customer message |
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
| `find_requests` | `reference`, `phone`, both optional | The requests of this chat. For any other, the reference **and** the phone must match |
| `propose_change` | `reference`, `phone`, `type`, `new_start_at` | A Change to show the customer |
| `hand_to_person` | `reason`, `summary` | `state`. The team reads the summary |
| `reply_to_customer` | `text`, `show`, `suggestions` | Ends the turn. `show` is `nothing`, `times`, `summary`, `details_form` or `change` |

To add a tool, write an `Input` class and a function, add both to `TOOLS`, and add its words to `STEPS`. The class's docstring and fields are all the AI knows about it.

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
- Typing "haan" or "confirm" doesn't confirm. Ask the customer to press the button.
- A prompt change needs evaluation results from before and after.
