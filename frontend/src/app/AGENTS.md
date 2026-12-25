# Customer chat: `/`

The customer picks a job or writes in Roman Urdu or English, fills in a short form, picks a time, checks everything and presses Confirm.

- **Design:** `chat-1-home` to `chat-5-confirmed` in `docs/design/`. `chat-6-change-time` and `chat-7-cancel` are not built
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
| `collecting`, and `draft.missing` has a detail | Details form | Aage barhein |
| `choosing_slot` | Days and times, from `days` | Keep this time |
| `reviewing` | Summary of the `draft`, with + and - | Confirm |
| `confirmed` | The `request` with its number | |
| `handed_over`, or a question from the AI | Messages only | |

A tap sends an `action` with its message, so code answers it. Typed words go to the AI. **Ya likh kar batayein** opens the message box on every step.

## API

| When | Function | Send | Get back |
|---|---|---|---|
| First visit | `customer.startChat()` | | `id`, `token`, `state`, `messages` |
| Opening | `customer.catalogue()` | | `services`, `products`, `areas` |
| Reload | `customer.getChat(chat)` | | `state`, `messages`, `days`, `draft`, `change`, `request` |
| Send | `customer.sendMessage(chat, message)` | See below | `message`, `state`, `days`, `draft`, `change` |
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
  "change": null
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
- **Waqt badlein** and **Cancel** on a confirmed booking send `to_person`, until moving and cancelling are built.
- `sender` can be `customer`, `ai`, `person` or `system`.

## Done when

- [ ] The chat is still there after a refresh
- [ ] Pressing Confirm twice makes one request
- [ ] A taken time shows new times, not a broken page
- [ ] It works at 390 px wide
