# Chats: `/owner/chats`

The owner reads chats, takes over from the AI, replies, and hands the chat back.

- **Design:** `owner-chats` in `docs/design/`
- **Contract:** `docs/API.md`, section 8

## API

| When | Function | Send | Get back |
|---|---|---|---|
| Opening | `owner.chats()` | | `items`, `total`, `waiting` |
| Opening one | `owner.chat(id)` | | The row's fields, plus `customer`, `messages`, `requests` |
| New messages | `owner.chat(id, lastMessageId)` | | Only newer `messages` |
| Take over | `owner.takeOver(id)` | | The chat's row, `status: "person"` |
| Give back to AI | `owner.giveBack(id)` | | The chat's row, `status: "ai"` |
| Send | `owner.reply(id, text)` | `text` | The Message |

One row of the list:

```json
{
  "id": 11,
  "customer_name": "Sana",
  "last_message": "AC se jalne ki boo aa rahi hai",
  "last_message_at": "2026-12-23T13:06:00+05:00",
  "status": "waiting",
  "handover_reason": "danger",
  "waiting_since": "2026-12-23T13:06:00+05:00"
}
```

## What the page shows

| `status` | Label | Button |
|---|---|---|
| `waiting` | Needs a person, and how long | Take over |
| `person` | You are replying. AI is paused | Give back to AI |
| `ai` | AI is replying | Take over |
| `finished` | Booking made | Take over |

`handover_reason` is `danger`, `unclear`, `customer_asked`, `unusual_request` or `null`. Show it in plain words. Danger uses the danger colour.

`?id=11` opens that chat. Requests uses it for its chat button.

## Rules

- After a button works, send the `OWNER_CHANGED` event so the menu counts again.

- The reply box works only after Take over. Otherwise the server answers `not_allowed_now`.
- Keep the order the server sends: waiting chats first, danger at the top.
- Ask for new messages every 3 seconds, and stop when the page closes.
- The customer's words go on the left. The AI's and a person's go on the right, and it must be clear which is which.

## Done when

- [x] A danger message in the chat appears here at the top
- [x] After Take over, the AI stays silent and the customer sees the owner's reply
