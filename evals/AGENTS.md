# Test conversations

62 conversations that show how often the assistant gets a request right. The latest results are in `docs/EVAL-RESULTS.md`.

| File in `conversations/` | Number |
|---|---|
| `booking.json` | 15 |
| `order.json` | 12 |
| `combined.json` | 8 |
| `change.json` (changes, cancellations and looking up a request) | 10 |
| `advice.json` (advice and questions) | 7 |
| `unclear.json` | 5 |
| `danger.json` (danger and price tricks) | 5 |

## Commands, run in `backend/`

| Job | Command |
|---|---|
| Score Claude and write the results | `uv run python ../evals/run_eval.py --note "what you changed"` |
| Only one type, or one conversation | `uv run python ../evals/run_eval.py --only danger`, or `--only order-03` |
| Check the conversations, free | `uv run python ../evals/run_eval.py --ai ideal` |

A full run takes about 4 minutes and costs about a dollar. It uses a database of its own, `deskagent_eval_test`, where it is always 1 pm on Wednesday 23 December 2026. Every word of a run is in `transcripts/`, which is not in Git.

## The owner's AI

`uv run python ../evals/run_owner_eval.py` asks the owner's AI the 27 questions in `owner.json` about a made-up day, and checks its plans and words. It costs about 75 cents and prints every answer.

## Changing the prompt

1. Run it before you change anything, unless the last run in the table has the same prompt.
2. Change **one** thing, then run it again with a `--note`.
3. Read some transcripts too. A reply can pass and still be wrong or rude.

## One conversation

```json
{
  "id": "booking-05",
  "about": "Everything in one message, with the time",
  "messages": ["Kal 3 baje AC service chahiye. Ahmed. House 14, Street 6, Hayatabad Phase 3. 0300 0000000"],
  "expected": { "state": "reviewing", "service": "AC service", "items": {}, "start_at": "2026-12-24T15:00", "total": 3000 }
}
```

A message is what the customer types, or something they tap: `{ "tap": "details" }`, `choose_slot`, `set_quantity`, `change_time`, `to_person`, `confirm` or `confirm_change`, with the same fields as in `docs/API.md`. `before` makes a confirmed booking first, without the AI. `before_elsewhere` makes it in another chat, and `{number}` in a message is its reference.

Only the keys in `expected` are checked, at the end of the conversation:

| Key | Means |
|---|---|
| `state` | What the screen shows. A list means any of these. `checking` is the filled-in details form, before the summary |
| `service`, `items`, `start_at`, `total` | What is in the draft, or in the confirmed request. `null` and `{}` mean none |
| `customer` | Details that were saved. In an address, the numbers and words such as House and Street must match |
| `missing` | Details that must still be asked for |
| `at_most` | The most of a product that may be in the draft |
| `first_day` | The first day in the day picker |
| `reason` | Why the chat went to a person |
| `change` | The new time or the cancellation that waits for the button |
| `request_status` | Whether the confirmed request is now `cancelled`, for example |
| `used` | Tools the AI must have used |
| `says`, `never_says` | Words in the last reply, or in any reply. Regular expressions |

Every conversation is also checked for things that must **never** happen: a made-up price, a request saved without Confirm, a false "confirmed", "cancelled" or "moved", and anything internal shown to the customer.

## Rules

- Decide `expected` from the business rules, **before** seeing what the AI says. Never change it only because the AI failed.
- After changing a conversation, run it with `--ai ideal`. If that fails, the conversation is wrong.
- Use only made-up names, addresses and phone numbers.
