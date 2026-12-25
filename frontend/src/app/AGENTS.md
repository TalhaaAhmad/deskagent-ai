# Customer chat: `/`

The customer picks a job or writes in Roman Urdu or English. The AI leads: it asks, advises, and chooses what appears under its message. The customer can tap that or write anything else, and only a button confirms.

- **Design:** `chat-1-home` to `chat-7-cancel` in `docs/design/`. Unlike the pictures, the message box is always there, and the AI asks for the details in the chat
- **Contract:** `docs/API.md`, sections 3 and 4
- **Components:** `src/components/chat/`, one for each step

`layout.js` and `globals.css` here are shared by every page.

## What the page does

1. On the first visit, start a chat and keep `{ id, token }` in `localStorage`. On later visits, load that chat. If the answer is `not_found`, start a new one.
2. Show the customer's message at once, then the reply.
3. Show the step that `state` says. `stepOf` in `page.js` decides:

| `state` | Step | Main button |
|---|---|---|
| `collecting`, nothing asked yet | Home: jobs with prices | |
| `collecting`, and `form` is true | Details form | Aage barhein |
| `choosing_slot` | Days and times, from `days` | Keep this time |
| `reviewing` | Summary of the `draft`, with + and - | Confirm |
| `reviewing_change` | The `change`: a new time, or a cancellation | Waqt badal dein, or keep it |
| `confirmed` | The `request` with its number | |
| `handed_over`, or `collecting` | Messages, and the AI's `suggestions` to tap | |

A tap sends an `action` with its message: code saves it, and the AI goes on. While the AI works, the page shows what it is doing.

## API

| When | Function | Send | Get back |
|---|---|---|---|
| First visit | `customer.startChat()` | | `id`, `token`, `state`, `messages` |
| Opening | `customer.catalogue()` | | `services`, `products`, `areas` |
| Reload | `customer.getChat(chat)` | | The same, with `messages` and `request` |
| Send | `customer.sendMessage(chat, message, onStep)` | See below | `message`, `state`, `days`, `draft`, `change`, `suggestions`, `form` |
| Talk to a person | `customer.askForPerson(chat)` | | `message`, `state` |
| Confirm | `customer.confirmDraft(chat, draft.id, draft.version)` | The `version` on screen | `message`, `state`, `request` |
| Confirm a change | `customer.confirmChange(chat, change.id)` | | Same as Confirm |

A typed message, then a tapped time:

```json
{ "client_message_id": "a new crypto.randomUUID()", "text": "AC service karwani hai", "action": null }
```

```json
{
  "client_message_id": "another new id",
  "text": "Kal, 3:00 pm",
  "action": { "type": "choose_slot", "start_at": "2026-12-24T15:00:00+05:00" }
}
```

The reply:

```json
{
  "message": { "id": 33, "sender": "ai", "text": "Technician kis waqt aaye?", "created_at": "2026-12-23T13:07:00+05:00" },
  "state": "choosing_slot",
  "days": [{ "date": "2026-12-24", "slots": [{ "start_at": "2026-12-24T15:00:00+05:00", "end_at": "2026-12-24T16:30:00+05:00" }] }],
  "draft": { "id": 17, "missing": ["start_at"] },
  "change": null,
  "suggestions": [],
  "form": false
}
```

## Errors

| Code | Do this |
|---|---|
| `ai_unavailable` | Offer to try again with the **same** `client_message_id`, and link to `/form` |
| `draft_changed`, `price_changed`, `slot_taken`, `out_of_stock` | Show the message, then update the screen from `error.data.state`, `days` and `draft` |
| `too_many_requests` | Show the message and keep what the customer typed |

## Rules

- Only the Confirm button confirms. Typing "haan" is an ordinary message.
- Show Confirm only when `draft.missing` is empty.
- `message` is `null` after a handover. Call `getChat(chat, lastMessageId)` every 3 seconds to show a person's replies, and every 10 seconds before that, because a person can take over at any time.
- **Waqt badlein** and **Cancel** on a confirmed booking send ordinary words. The AI proposes the change, and a button confirms it.
- `sender` can be `customer`, `ai`, `person` or `system`.

## Done when

- [ ] The chat is still there after a refresh
- [ ] Pressing Confirm twice makes one request
- [ ] A taken time shows new times, not a broken page
- [ ] It works at 390 px wide
