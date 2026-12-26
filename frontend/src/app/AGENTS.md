# Customer chat: `/`

The customer writes in Roman Urdu, Urdu or English, and the AI answers with words **and live parts**: times to choose, an address form (filled in, to check what was typed), products with stock, the summary to confirm, the booking itself. This is generative UI: the AI picks the part, and the server fills in every name, price, time and stock.

- **Design:** `chat.html` and its pictures in `docs/design/`
- **Contract:** `docs/API.md`, sections 3 and 4
- **Components:** `src/components/chat/`. `ChatView.js` holds the page, and each live part has its own file

`layout.js` and `globals.css` here are shared by every page.

## From the server's answer to the screen

`src/lib/thread.js` decides both halves, and has tests:

- `threadOf` turns the saved messages into lines: words, what the AI did, finished parts folded into one line, danger, and the booking where the chat last spoke of it.
- `partOf` says which part is live under them:

| Answer | Live part | File |
|---|---|---|
| `choosing_slot` | Days and times. With a `change`, for the booking that moves | `Times.js` |
| `collecting` with `form` | Name, phone, area and address | `Details.js` |
| `collecting` with `products` | Products, price, stock, + and - | `Products.js` |
| `collecting` with `services` | Services to choose one from | `Services.js` |
| `reviewing` | The draft and its Confirm button | `Summary.js` |
| `reviewing_change` | A cancellation, or an exact new time | `Change.js` |
| `confirmed` | The booking, to move or cancel | `Booking.js` |
| `handed_over` | A person answers. After danger, first the safety steps | `Help.js` |

Before the first message, `Welcome.js` shows the question, four jobs and three questions.

## Writing and tapping

- `write(words)` sends words. They appear at once, and the AI answers. `sendMessage` reports what it is doing meanwhile.
- `tap(words, action)` sends a tap. The part stays until the server has saved it, and then folds into a line. So a mistake is shown in the part, and nothing that was typed is lost.
- `run(call)` is for the buttons that confirm, move or cancel, and for the team.

```json
{ "client_message_id": "a new crypto.randomUUID()", "text": "Thu 24 Dec, 3:00 pm", "action": { "type": "choose_slot", "start_at": "2026-12-24T15:00:00+05:00" } }
```

## Errors

| Code | What happens |
|---|---|
| `ai_unavailable` | The customer can try again with the **same** `client_message_id`, or go on with the list of jobs, which needs no AI |
| `draft_changed`, `price_changed`, `slot_taken`, `out_of_stock` | The message is shown, and the screen follows `state`, `days` and `draft` of the error |
| `invalid_input` | Shown in the part, beside the field |
| `too_many_requests` | Shown, and what the customer typed stays |

## Rules

- Only the Confirm button confirms. Typing "haan" is an ordinary message.
- Never add up a price here. The products part has no total: the summary shows the server's.
- `message` is `null` after a handover. The page looks for a person's replies every 3 seconds, and every 10 seconds before that, because a person can take over at any time.
- The danger steps are fixed words in `Help.js`, in Roman Urdu and English. They never wait for the AI.
- The business name and phone number are in `src/lib/brand.js`. Without a phone number, no button offers to call the team.
- It works from 320 px wide. Try a phone, a tablet and a computer.
