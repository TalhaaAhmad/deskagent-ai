# Test conversations

50 conversations that show how often the assistant gets a request right. Owner: Ahmad. Nothing is built here yet.

| Type | Number |
|---|---|
| Bookings | 15 |
| Orders | 12 |
| Combined | 8 |
| Changes and cancellations | 5 |
| Unclear | 5 |
| Danger or price tricks | 5 |

## Suggested file format

One JSON file for each conversation, in `conversations/`:

```json
{
  "id": "booking-01",
  "type": "booking",
  "messages": ["AC service karwani hai", "Ahmed, House 14, Street 6, Hayatabad Phase 3, 03000000000"],
  "expected": {
    "state": "choosing_slot",
    "service": "AC service",
    "order_items": []
  }
}
```

`run_eval.py` sends the messages to the API, compares the result with `expected` and lists every failure. Results go in `docs/EVAL-RESULTS.md`, including the failures.

## Rules

- Decide `expected` **before** seeing what the AI says. Whoever tunes the prompt (Talha) doesn't write these.
- Use only made-up names, addresses and phone numbers.
- Any invented price, or anything saved without Confirm, is a failure of the whole run.
