# Chats: `/owner/chats`

The owner reads chats, takes over from the AI, replies, and hands the chat back.

- **Design:** `owner-chats.html` and its picture in `docs/design/`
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
| `waiting` | How long, in red, and in the chat when and why the AI stopped | Take over |
| `person` | You | Give back to AI |
| `ai` | When the last message came | Take over |
| `finished` | Booked | Take over |

`handover_reason` is `danger`, `unclear`, `customer_asked`, `unusual_request` or `null`. Show it in plain words. Danger uses the danger colour.

`?id=11` opens that chat. Requests uses it for its chat button.

## Rules

- After a button works, send the `OWNER_CHANGED` event so the menu counts again.

- The server accepts a reply only after a takeover, otherwise it answers `not_allowed_now`. Writing in the box takes over first, then sends.
- A request stands in the chat where it was confirmed, and opens in Requests. `src/lib/ownerThread.js` works out the order.
- On a phone or tablet the list or one chat fills the page.
- Keep the order the server sends: waiting chats first, danger at the top.
- Ask for new messages every 3 seconds, and stop when the page closes.
- The customer's words go on the left. The AI's and a person's go on the right, and it must be clear which is which.

## Done when

- [x] A danger message in the chat appears here at the top
- [x] After Take over, the AI stays silent and the customer sees the owner's reply
