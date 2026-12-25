# Agent: the AI's tools and safety checks

This folder turns a customer's message into a reply. The AI chooses tools and words. Code checks everything it does.

## What happens to each message

1. `danger.py` checks the text in code. Danger skips the AI, sends a fixed safety message and hands the chat over.
2. Whatever the customer taps (the details form, a time, + and -) is saved and answered in code. The AI isn't asked at all, except after the form when its last message had a question: the form may answer it.
3. `loop.py` lets the AI call tools, up to `MAX_STEPS`, until it has a reply.
4. `checks.py` refuses a draft with details the customer never wrote, and a reply with a made-up price or a false "confirmed". The AI gets one retry.
5. The state comes from the draft, never from the AI. The reply and the state are saved together.

## Files

| File | Holds | Built |
|---|---|---|
| `loop.py` | `answer(llm, db, chat, system, messages, known)`. Raises `TooManySteps`, which must hand the chat over | Yes |
| `chat.py` | `reply(...)`: everything that happens to one customer message | Yes |
| `tools.py` | The tools, their descriptions and the log | The six **Sun** tools |
| `prompts.py` | The rules, which never change, and what is true now: the date, areas and draft | Yes |
| `danger.py` | `is_danger(text)` and the fixed safety message | Yes |
| `checks.py` | Compares the draft with what the customer wrote, and the reply's prices with what the tools returned | Yes |

## Tools

Each returns `{"ok": true, "data": ...}` or `{"ok": false, "error": {"code", "message"}}`. The contract is `docs/API.md`, section 9.

| Tool | Input | `data` | Service it calls |
|---|---|---|---|
| `search_catalog` | `query`, `kind` | Matching items | `catalogue.search` |
| `get_price` | `kind`, `id` | `price`, `visit_fee` | `catalogue.get_price` |
| `check_slots` | `service_id`, `area`, `date` | Free times | `slots.free_slots` |
| `check_stock` | `product_id`, `quantity` | `available`, `stock` | `stock.check` |
| `create_draft` | `customer`, `booking`, `order_items` | A Draft with `missing` | `requests.save_draft` |
| `hand_to_person` | `reason` | `state` | `conversations.hand_over` |
| `find_request` | `reference`, `phone` | A short request | `changes.find` |
| `propose_change` | `request_id`, `type`, `new_start_at` | A Change | `changes.propose` |
| `search_faqs` | `query` | Approved answers | `faqs.search` |

To add a tool, write an `Input` class and a function, and add both to `TOOLS`. The class's docstring and fields are all the AI knows about it.

## Rules

- **Never add a confirm tool.** Never add a price, discount or total to a tool's input.
- The server passes `conversation_id`. It is never one of the AI's arguments.
- A tool checks its own input and returns an error the AI can read. It never trusts the AI's values.
- Ask for each field in the draft's `missing`, including the customer's name.
- "kal" and "parson" can mean past or future. Show the full date and let the customer check it.
- If two items match, ask which one. Don't pick.
- Typing "haan" or "confirm" doesn't confirm. Ask the customer to press the button.
- A prompt change needs evaluation results from before and after.
