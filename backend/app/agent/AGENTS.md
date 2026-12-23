# Agent: the AI's tools and safety checks

This folder turns a customer's message into a reply. The AI chooses tools and words. Code checks everything it does.

## What happens to each message

1. `danger.py` checks the text in code. Danger skips the AI, sends a fixed safety message and hands the chat over.
2. `loop.py` lets the AI call tools, up to `MAX_STEPS`, until it has a reply.
3. `checks.py` compares the draft with what the customer wrote. One failure gives the AI one retry. A second failure asks the customer.
4. The route saves the reply and returns `ChatReply`.

## Files

| File | Holds | Built |
|---|---|---|
| `loop.py` | `answer(llm, db, conversation_id, messages)`. Raises `TooManySteps`, which must hand the chat over | Yes |
| `tools.py` | The tools, their descriptions and the log | `search_catalog` only |
| `prompts.py` | The system prompt | First version |
| `danger.py` | `is_danger(text)` | |
| `checks.py` | Checks for quantities, dates, items and phone numbers | |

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

To add a tool, write the function and add it to `TOOLS`. Its `description` is all the AI knows about it.

## Rules

- **Never add a confirm tool.** Never add a price, discount or total to a tool's input.
- The server passes `conversation_id`. It is never one of the AI's arguments.
- A tool checks its own input and returns an error the AI can read. It never trusts the AI's values.
- Ask for each field in the draft's `missing`, including the customer's name.
- "kal" and "parson" can mean past or future. Show the full date and let the customer check it.
- If two items match, ask which one. Don't pick.
- Typing "haan" or "confirm" doesn't confirm. Ask the customer to press the button.
- A prompt change needs evaluation results from before and after.
