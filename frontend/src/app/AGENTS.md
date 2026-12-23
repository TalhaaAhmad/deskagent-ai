# Customer chat: `/`

The customer writes in Roman Urdu or English, picks a time, checks a slip and presses Confirm.

- **Design:** `chat-1-choose-time`, `chat-2-summary`, `chat-3-confirmed`, `chat-4-change-time`, `chat-5-cancel` in `docs/design/`
- **Contract:** `docs/API.md`, sections 3 and 4
- **Components go in:** `src/components/chat/`, such as `MessageBubble`, `SlotButtons` and `RequestSlip`

`layout.js` and `globals.css` here are shared by every page.

## What the page does

1. On the first visit, start a chat and keep `{ id, token }` in `localStorage`.
2. On later visits, load that chat. If the answer is `not_found`, start a new one.
3. Show the customer's message at once, then the reply.
4. Show what `state` says:

| `state` | Show under the messages |
|---|---|
| `collecting` | Nothing extra |
| `choosing_slot` | The `slots` buttons |
| `reviewing` | The `draft` slip with Confirm and Change |
| `reviewing_change` | The `change` slip with Confirm and Keep |
| `confirmed` | The `request` slip with its reference number |
| `handed_over` | "A person will contact you" |

## API

| When | Function | Send | Get back |
|---|---|---|---|
| First visit | `customer.startChat()` | | `id`, `token`, `state`, `messages` |
| Reload | `customer.getChat(chat)` | | `state`, `messages`, `slots`, `draft`, `change`, `request` |
| Send | `customer.sendMessage(chat, message)` | See below | `message`, `state`, `slots`, `draft`, `change` |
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
  "slots": [{ "start_at": "2026-12-24T15:00:00+05:00", "end_at": "2026-12-24T16:30:00+05:00" }],
  "draft": null,
  "change": null
}
```

## Errors

| Code | Do this |
|---|---|
| `ai_unavailable` | Offer to try again with the **same** `client_message_id`, and link to `/form` |
| `draft_changed`, `price_changed`, `slot_taken`, `out_of_stock` | Show the message, then update the screen from `error.data.state`, `slots` and `draft` |
| `too_many_requests` | Show the message and keep what the customer typed |

## Rules

- Only the Confirm button confirms. Typing "haan" is an ordinary message.
- Show Confirm only when `draft.missing` is empty.
- `message` is `null` after a handover. Call `getChat(chat, lastMessageId)` every 3 seconds to show a person's replies.
- **Change** on the slip, "Doosra din dekhein" and "Keep old time" have no endpoint. Send their words as an ordinary message.
- `sender` can be `customer`, `ai`, `person` or `system`.

## Done when

- [ ] The chat is still there after a refresh
- [ ] Pressing Confirm twice makes one request
- [ ] A taken time shows new times, not a broken page
- [ ] It works at 390 px wide
