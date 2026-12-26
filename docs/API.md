# DeskAgent API contract

This covers the complete product, and all of it is built.

To change anything here, tell the other two people first, then edit this file, then the code.

## 1. All endpoints

### Customer

| Method | Path | Purpose | When |
|---|---|---|---|
| GET | `/api/health` | Is the server running, is the AI live or mock, and does voice work? | Sun |
| POST | `/api/conversations` | Start a chat | Sun |
| GET | `/api/conversations/{id}` | Reload a chat or get new messages | Sun |
| POST | `/api/conversations/{id}/messages` | Send a message or choose a time | Sun |
| POST | `/api/conversations/{id}/messages/live` | The same, and hear what the AI is doing meanwhile | Sun |
| POST | `/api/conversations/{id}/voice` | Keep a recording, and write down what was said | Voice |
| GET | `/api/conversations/{id}/messages/{message_id}/sound` | Hear a voice message | Voice |
| POST | `/api/conversations/{id}/handover` | Talk to a person | Sun |
| POST | `/api/drafts/{id}/confirm` | Confirm a booking, an order or both | Sun |
| POST | `/api/changes/{id}/confirm` | Confirm a new time or a cancellation | Sun |
| GET | `/api/catalogue` | Active services, products and areas, for the home screen and forms | Sun |
| GET | `/api/slots` | More free times, without asking the AI | Sun |

### Owner

| Method | Path | Purpose | When |
|---|---|---|---|
| GET | `/api/owner/requests` | List, search and filter | Sun |
| GET | `/api/owner/requests/{id}` | One request in full | Sun |
| GET | `/api/owner/requests/{id}/technicians` | Technicians free for this visit | Sun |
| PUT | `/api/owner/requests/{id}/technician` | Assign a technician | Sun |
| GET | `/api/owner/services` | List services | Sun |
| GET | `/api/owner/products` | List products | Sun |
| POST | `/api/auth/login` | Sign in | Sun |
| POST | `/api/auth/logout` | Sign out | Sun |
| GET | `/api/auth/me` | Who is signed in? | Sun |
| GET | `/api/owner/today` | Visits, orders to pack and waiting chats | Sun |
| POST | `/api/owner/assistant/live` | Ask the owner's AI | Sun |
| POST | `/api/owner/assistant/approve` | The owner's yes to a plan | Sun |
| POST | `/api/owner/voice`, `/api/owner/voice/speech` | Speak to the assistant, and hear its answer | Voice |
| GET | `/api/owner/assistant/prepared` | Plans that are ready for waiting chats | Sun |
| DELETE | `/api/owner/assistant/prepared/{conversation_id}` | Drop one of them | Sun |
| PATCH | `/api/owner/requests/{id}` | Edit time, address or items | Sun |
| POST | `/api/owner/requests/{id}/status` | Complete or cancel | Sun |
| POST | `/api/owner/requests/{id}/pack` | Mark an order packed | Sun |
| POST | `/api/owner/services` | Add a service | Sun |
| PATCH | `/api/owner/services/{id}` | Edit or pause a service | Sun |
| POST | `/api/owner/products` | Add a product | Sun |
| PATCH | `/api/owner/products/{id}` | Edit a product or its stock | Sun |
| GET | `/api/owner/technicians` | List technicians | Sun |
| POST | `/api/owner/technicians` | Add a technician | Sun |
| PATCH | `/api/owner/technicians/{id}` | Edit a technician | Sun |
| GET | `/api/owner/availability` | Working hours and time off | Sun |
| PUT | `/api/owner/availability/days` | Set the hours of whole days | Sun |
| POST | `/api/owner/availability` | Add working hours or time off | Sun |
| DELETE | `/api/owner/availability/{id}` | Remove an entry | Sun |
| GET | `/api/owner/faqs` | List approved answers | Sun |
| POST | `/api/owner/faqs` | Add an answer | Sun |
| PATCH | `/api/owner/faqs/{id}` | Edit or pause an answer | Sun |
| GET | `/api/owner/conversations` | List chats | Sun |
| GET | `/api/owner/conversations/{id}` | Read one chat | Sun |
| GET | `/api/owner/conversations/{id}/messages/{message_id}/sound` | Hear a voice message | Voice |
| POST | `/api/owner/conversations/{id}/take-over` | Pause the AI and reply yourself | Sun |
| POST | `/api/owner/conversations/{id}/give-back` | Let the AI reply again | Sun |
| POST | `/api/owner/conversations/{id}/messages` | Reply as a person | Sun |

## 2. Rules for every endpoint

- Requests and responses are JSON. Field names use `snake_case`.
- IDs are whole numbers.
- Money is a whole number of rupees: `4200`, not `"Rs 4,200"`. The screen adds "Rs".
- Times include the offset: `2026-12-24T15:00:00+05:00`. Dates are `2026-12-24`.
- Phone numbers are text with 11 digits: `"03000000000"`.
- A missing value is `null`. An empty list is `[]`.
- Lists accept `limit` (default 50, maximum 100) and `offset`, and return `total`.
- `POST` that creates something returns `201`. Everything else returns `200`, except `DELETE` and logout, which return `204` with no body.

### Access

- **Customer:** starting a chat returns a secret `token`. Send it as `X-Chat-Token` on every later customer call. A wrong token gets `404`, so nobody can discover other chats.
- **Owner:** signing in sets a `session` cookie (`HttpOnly`, `SameSite=Lax`, and `Secure` when online). Without it, `/api/owner/...` returns `401`.

### Errors

Every error has this shape. `code` is for the program and `message` is safe to show.

```json
{
  "error": {
    "code": "invalid_input",
    "message": "Check the phone number.",
    "fields": { "phone": "Enter 11 digits, starting with 03." }
  }
}
```

`fields` is `{}` when no single field is wrong. FastAPI's default error looks different, so add one handler that converts it.

| Status | Code | Meaning |
|---|---|---|
| 401 | `not_signed_in` | Owner needs to sign in |
| 401 | `wrong_login` | Email or password is wrong |
| 404 | `not_found` | It doesn't exist, or the chat token is wrong |
| 409 | `draft_changed` | The customer is looking at an old summary |
| 409 | `draft_incomplete` | Something is still missing |
| 409 | `price_changed` | A price changed since the summary was shown |
| 409 | `slot_taken` | Someone else took the time |
| 409 | `out_of_stock` | Not enough stock |
| 409 | `technician_busy` | The technician has another visit or is off |
| 409 | `request_changed` | Someone else edited this request |
| 409 | `not_allowed_now` | For example, completing a cancelled request |
| 422 | `invalid_input` | A field is missing or wrong |
| 429 | `too_many_requests` | Slow down |
| 500 | `server_error` | Unexpected problem. Never send technical details |
| 503 | `ai_unavailable` | The AI didn't answer |
| 503 | `voice_unavailable` | Speaking or listening doesn't work now. Writing does |

## 3. Shared shapes

### Message

```json
{
  "id": 31,
  "sender": "ai",
  "text": "Technician kis waqt aaye?",
  "created_at": "2026-12-23T13:06:00+05:00",
  "work": "Khali waqt dekhe",
  "card": "times",
  "tap": null,
  "voice": false
}
```

- `sender` is `customer`, `ai`, `person` or `system`.
- `work` says what the AI did for this answer, and `card` which live part it showed under it: `times`, `details`, `summary`, `change`, `products`, `services`, `booking` or `danger`. Both are `null` when there is nothing to say.
- `tap` is set when a customer's message was a tap and not words, such as `choose_slot`.
- `voice` is `true` for a voice message: a recording from the customer, or the AI's answer to one. `text` is what is said in it.

### Draft

A draft is a row in `requests` with status `draft`, so `draft.id` and the later `request.id` are the same.

```json
{
  "id": 17,
  "version": 2,
  "missing": [],
  "details_checked": true,
  "customer": {
    "name": "Ahmed",
    "phone": "03000000000",
    "area": "Hayatabad",
    "address": "House 14, Street 6, Hayatabad Phase 3"
  },
  "booking": {
    "service_id": 1,
    "service_name": "AC service",
    "skill": "ac",
    "problem": "1.5 ton Gree",
    "start_at": "2026-12-24T15:00:00+05:00",
    "end_at": "2026-12-24T16:30:00+05:00",
    "price": 2500,
    "visit_fee": 500
  },
  "order_items": [
    {
      "product_id": 1,
      "product_name": "Gree remote",
      "quantity": 1,
      "unit_price": 1200,
      "line_total": 1200
    }
  ],
  "total": 4200
}
```

- `booking` is `null` for an order only. `order_items` is `[]` for a booking only.
- `total` = service price + visit fee + all line totals. Only the server calculates it.
- `missing` can contain `name`, `phone`, `area`, `address`, `start_at`. The AI asks for each one, including the name. Show Confirm only when it is empty.
- `details_checked` is `true` once the customer sent the details form, or the owner approved the details in an offer. While it is `false` and nothing is missing, the chat shows the form, filled in, before the summary. New details have to be checked again.
- Misspelled words in `address` are corrected when it is saved: "hose numbar 14, strat 6" becomes "House number 14, Street 6". Numbers and names stay as they were written.
- `version` goes up by 1 whenever anything in the draft changes.

### Request

The same fields as a draft without `missing` and `details_checked`, plus these:

```json
{
  "id": 17,
  "reference": "2417",
  "version": 3,
  "status": "confirmed",
  "type": "both",
  "needs": ["technician", "packing"],
  "next_step": "assign",
  "order_status": "to_pack",
  "technician": null,
  "conversation_id": 9,
  "confirmed_at": "2026-12-23T13:10:00+05:00"
}
```

- `status`: `confirmed`, `completed`, `cancelled`
- `type`: `visit`, `order`, `both`
- `order_status`: `to_pack`, `packed`, or `null` for a visit only
- `technician`: `null` or `{ "id": 1, "name": "Bilal" }`
- `needs` is worked out by the server, not stored. It is `[]` for completed and cancelled requests.
- `next_step` is the one thing the owner should do now: `assign` a technician, `pack` the order, `finish` (going ahead, then mark it completed) or `done`.

## 4. Customer endpoints

### GET `/api/health`

```json
{ "status": "ok", "ai_mode": "mock", "voice": { "listen": true, "speak": true } }
```

`voice.listen`: show the microphone. `voice.speak`: answers can be heard. Without it, the website shows their words. Both are `false` without an ElevenLabs key.

### POST `/api/conversations`

Request. `channel` is `web`, or `form` for a chat that was opened to book without the AI.

```json
{ "channel": "web" }
```

Response `201`

```json
{
  "id": 9,
  "token": "a-long-random-secret",
  "state": "collecting",
  "messages": [
    {
      "id": 30,
      "sender": "ai",
      "text": "Assalam o alaikum. Aap ko kya chahiye?",
      "created_at": "2026-12-23T13:05:00+05:00"
    }
  ]
}
```

The token is shown only once. Keep it in the browser with the chat ID.

### POST `/api/conversations/{id}/messages`

Request

```json
{
  "client_message_id": "5b1f7c1e-2d53-4c55-9b0a-0c6f6b8a1d11",
  "text": "AC service karwani hai, aur naya remote bhi chahiye",
  "action": null
}
```

When the customer taps a time, send the words they tapped and an action:

```json
{
  "client_message_id": "c0a4be0e-6f0b-4b5e-8f3d-9a0f5a3d7e22",
  "text": "Kal, 3:00 pm",
  "action": { "type": "choose_slot", "start_at": "2026-12-24T15:00:00+05:00" }
}
```

Anything the customer taps is an `action`, and code saves it. When the next step is clear, code also answers, at once and in the customer's language: first the time, then the address, then the summary. Details that were typed come back in the filled-in form first, to check. When the AI had asked something that no button answers, such as a brand, the AI goes on from the tap itself. `text` is what the chat shows.

| `action.type` | Other fields | What it does |
|---|---|---|
| `choose_service` | `service_id` | Puts this service in the draft |
| `choose_products` | `items` (`product_id`, `quantity`) | Puts these products in the draft. A visit in it stays |
| `choose_slot` | `start_at` | Puts this time in the draft. For a booking that moves, confirm the change with the time instead |
| `details` | `customer` (`name`, `phone`, `area`, `address`), `problem` (optional) | Saves the name and address, and sets `details_checked`. If the chosen time isn't free in that area, it shows other times |
| `set_quantity` | `product_id`, `quantity` | Changes a quantity. 0 removes the product. `message` is `null`: the AI isn't asked |
| `change_time`, `change_details`, `change_products` | | Shows that part again. `message` is `null` too |
| `show_services`, `show_products` | | Everything we do, or have in stock |
| `keep` | | Leaves the booking as it is, after a cancellation or a new time was proposed |
| `to_person` | | Hands the chat to a person, without asking the AI |

After `invalid_input` or `out_of_stock` from a tap, nothing is saved, not even the message.

- `text`: 1 to 1,000 characters.
- `recording_id` (optional): sends a recording as a voice message. The words then come from the recording, not from `text`, and there is no `action`. The answer is a voice message too.
- `client_message_id`: a new random ID for each message. Sending the same ID again returns the first result, so a retry never repeats a message.

Response `200`

```json
{
  "message": {
    "id": 33,
    "sender": "ai",
    "text": "Gree ka remote stock mein hai. Technician kis waqt aaye?",
    "created_at": "2026-12-23T13:07:00+05:00"
  },
  "state": "choosing_slot",
  "days": [
    {
      "date": "2026-12-24",
      "slots": [
        { "start_at": "2026-12-24T10:00:00+05:00", "end_at": "2026-12-24T11:30:00+05:00" }
      ]
    },
    { "date": "2026-12-25", "slots": [] }
  ],
  "draft": null,
  "change": null,
  "suggestions": [],
  "form": false,
  "services": [],
  "products": [],
  "request": null
}
```

**Generative UI:** the AI chooses which live part the customer sees under its message. It gives only the ids, and code checks that the part can be shown and fills in every name, price, time and stock. `suggestions` holds up to four short answers to tap: send the words as an ordinary message. `form` is `true` when the AI offers the details form, and also when the customer has to check typed details before the summary.

`days` holds up to four working days, starting with the first one that has free times. A day with no `slots` is full or closed. `draft` is the open draft in every state except `confirmed` and `handed_over`, and `null` when there is none.

**The screen follows `state`:**

| `state` | Show |
|---|---|
| `collecting` | Reply and its `suggestions`, the address form when `form` is `true`, or the list in `products` or `services` |
| `choosing_slot` | Reply, the `days` and their times. With a `change`, they are for the booking that moves |
| `reviewing` | Reply and the `draft` with Confirm and Change |
| `reviewing_change` | Reply and the `change`, with a button to confirm it |
| `confirmed` | Reply and the confirmed `request` |
| `handed_over` | Reply and "A person will contact you" |

- A danger message returns `handed_over` with a fixed safety message, without asking the AI.
- While a chat is handed over, `message` is `null`: the message is saved, but the AI doesn't reply.
- Typing "confirm" or "haan" doesn't confirm. The AI asks the customer to tap Confirm. Under the filled-in details form a clear yes does say that the details are right, and the summary comes next.
- After `confirmed`, a new message can start another request in the same chat.

Errors: `invalid_input`, `too_many_requests`, `ai_unavailable`. After `ai_unavailable`, send the same `client_message_id` again to retry.

### POST `/api/conversations/{id}/messages/live`

The same request. The answer is one JSON object on each line, sent as it happens:

```text
{"step": "Khali waqt dekhe ja rahe hain"}
{"reply": { ... the response above ... }}
```

An error is the last line instead: `{"status": 503, "error": { ... }}`. The reply comes whole, because its prices are checked before anyone sees it.

### GET `/api/conversations/{id}`

Optional: `?after=33` returns only messages with a higher ID. The chat page calls this every 3 seconds while a person has the chat, and every 10 seconds otherwise, because a person can take over at any time.

```json
{
  "id": 9,
  "state": "reviewing",
  "messages": [],
  "days": [],
  "draft": null,
  "change": null,
  "suggestions": [],
  "form": false,
  "request": null
}
```

`request` is the last request confirmed in this chat, or `null`.

### POST `/api/conversations/{id}/voice`

The body is the recording itself, up to 1.5 MB. `Content-Type` is `audio/webm`, `audio/mp4` or `audio/ogg`.

```json
{ "text": "AC service chahiye", "recording_id": 12 }
```

Urdu comes back in Roman Urdu, with every number as it was heard. The recording is kept, but it isn't in the chat yet: send a message with its `recording_id`. Each recording can be sent once. Nobody checks the words before they are sent, so the form with the details and the summary matter even more: the customer sees there what was understood.

Errors: `invalid_input` (also when nothing was said), `too_many_requests`, `voice_unavailable`.

### GET `/api/conversations/{id}/messages/{message_id}/sound`

The sound of one voice message: the customer's recording as it was made, or the AI's answer as an MP3. The answer is spoken when somebody first listens, and then kept, so it is paid for once. Other messages are `not_found`. The browser needs the `X-Chat-Token` header, so it can't be the `src` of an `audio` element.

Errors: `not_found`, `too_many_requests`, `voice_unavailable`.

### POST `/api/conversations/{id}/handover`

No body. Calling it twice does nothing extra.

```json
{
  "message": {
    "id": 40,
    "sender": "system",
    "text": "Hamari team aap se rabta karegi.",
    "created_at": "2026-12-23T13:09:00+05:00"
  },
  "state": "handed_over"
}
```

### POST `/api/drafts/{id}/confirm`

Request. Send the version that is on the customer's screen.

```json
{ "version": 2 }
```

Response `200`

```json
{
  "message": {
    "id": 36,
    "sender": "system",
    "text": "Booking confirm ho gayi. Aap ka number 2417 hai.",
    "created_at": "2026-12-23T13:10:00+05:00"
  },
  "state": "confirmed",
  "request": { "id": 17, "reference": "2417", "status": "confirmed", "total": 4200 }
}
```

`request` is the full Request shape; it is shortened here.

**What the server does, in one transaction:**

1. If it is already confirmed, return the same request.
2. Check the chat token, the version and that nothing is missing.
3. Check prices, the time slot and stock again.
4. Reduce stock, save everything and create the reference.
5. If any check fails, save nothing.

While a person has the chat, confirming answers `not_allowed_now`.

Errors: `draft_changed`, `draft_incomplete`, `price_changed`, `slot_taken`, `out_of_stock`. These also return the new `state`, `days` and `draft` beside `error`, so the screen can update. After `slot_taken`, the draft has no time until the customer picks another one.

```json
{
  "error": { "code": "slot_taken", "message": "Ye waqt abhi book ho gaya hai.", "fields": {} },
  "state": "choosing_slot",
  "days": [
    {
      "date": "2026-12-24",
      "slots": [
        { "start_at": "2026-12-24T10:00:00+05:00", "end_at": "2026-12-24T11:30:00+05:00" }
      ]
    },
    { "date": "2026-12-25", "slots": [] }
  ],
  "draft": { "id": 17, "missing": ["start_at"] }
}
```

### POST `/api/changes/{id}/confirm`

The AI proposes the change in the chat, in this shape:

```json
{
  "id": 4,
  "request_id": 17,
  "reference": "2417",
  "summary": "AC service, Gree remote",
  "skill": "ac",
  "type": "reschedule",
  "old_start_at": "2026-12-24T15:00:00+05:00",
  "new_start_at": "2026-12-26T10:00:00+05:00"
}
```

`type` is `reschedule` or `cancel`. `new_start_at` is `null` for `cancel`, and also while the customer still has to choose the new time. Then send it with the button, and choosing and confirming are one press:

```json
{ "start_at": "2026-12-26T10:00:00+05:00" }
```

Otherwise there is no request body. The response matches draft confirm. The time is checked again inside the locked transaction. The technician stays if they are free at the new time. Cancelling frees the time and returns unpacked stock.

Errors: `slot_taken`, `request_changed`, `not_allowed_now`, `invalid_input`. Nothing changed, and `state` is `collecting`. After `slot_taken` for a time the customer chose, it is `choosing_slot`, with other times.

### Catalogue and free times

**GET `/api/catalogue`**

```json
{
  "services": [
    { "id": 1, "name": "AC service", "skill": "ac", "duration_min": 90, "price": 2500, "visit_fee": 500 }
  ],
  "products": [
    { "id": 1, "name": "Gree remote", "size": null, "price": 1200, "in_stock": true }
  ],
  "areas": ["Gulbahar", "Hayatabad", "Saddar", "University Town"]
}
```

**GET `/api/slots?service_id=1&area=Hayatabad&date=2026-12-24`**

The first day with free times from `date` on, and the working days after it: up to four, as `days` in the chat. Without `date`, from today. Without `area`, the times that are free in every area. On a day without any, those of at least one area: saving the address checks the time again.

```json
{
  "days": [
    {
      "date": "2026-12-24",
      "slots": [{ "start_at": "2026-12-24T10:00:00+05:00", "end_at": "2026-12-24T11:30:00+05:00" }]
    }
  ]
}
```

## 5. Owner: requests

### GET `/api/owner/requests`

| Filter | Values |
|---|---|
| `step` | `assign`, `pack`, `finish`, `done`, the same as `next_step`. `you` is `assign` and `pack` together |
| `search` | Name, phone or reference |

Drafts are never listed. Newest first.

```json
{
  "items": [
    {
      "id": 17,
      "reference": "2417",
      "customer_name": "Ahmed",
      "summary": "AC service, Gree remote",
      "skill": "ac",
      "type": "both",
      "start_at": "2026-12-24T15:00:00+05:00",
      "technician": null,
      "total": 4200,
      "status": "confirmed",
      "needs": ["technician", "packing"],
      "next_step": "assign"
    }
  ],
  "total": 1,
  "counts": { "all": 1, "assign": 1, "pack": 0, "finish": 0, "done": 0 }
}
```

### GET `/api/owner/requests/{id}`

Returns the full Request.

### GET `/api/owner/requests/{id}/technicians`

Technicians who have the skill, cover the area and are free for the whole visit.

```json
{ "items": [{ "id": 1, "name": "Bilal" }, { "id": 3, "name": "Usman" }] }
```

### PUT `/api/owner/requests/{id}/technician`

```json
{ "technician_id": 1, "version": 3 }
```

Send `null` to remove the technician. Returns the full Request.

Errors: `technician_busy`, `request_changed`, `not_allowed_now`.

### PATCH `/api/owner/requests/{id}`

Send `version` and only the fields that change. `order_items` replaces the whole list. Returns the full Request.

```json
{ "version": 4, "start_at": "2026-12-26T10:00:00+05:00" }
```

Allowed fields: `start_at`, `address`, `phone`, `problem`, `order_items` (each with `product_id` and `quantity`). Any other field is refused. If the assigned technician isn't free at the new time, the technician is removed.

- A product that was in the order keeps its price. A new one gets today's.
- Only the difference is taken from the stock or given back.
- The items of a packed order can't change.

Errors: `invalid_input`, `slot_taken`, `out_of_stock`, `request_changed`, `not_allowed_now`.

### POST `/api/owner/requests/{id}/status`

```json
{ "status": "completed", "version": 5 }
```

`status` is `completed` or `cancelled`. Only a confirmed request can change, and only one with nothing left to assign or pack can be completed. Cancelling frees the time and returns stock that isn't packed. Returns the full Request.

### POST `/api/owner/requests/{id}/pack`

```json
{ "version": 5 }
```

Changes `order_status` to `packed`. Returns the full Request.

### GET `/api/owner/today?date=2026-12-23`

Without `date`, it is today.

```json
{
  "date": "2026-12-23",
  "is_today": true,
  "opens_at": "2026-12-23T09:00:00+05:00",
  "closes_at": "2026-12-23T18:00:00+05:00",
  "counts": { "visits": 8, "unassigned": 1, "orders_to_pack": 3, "waiting_chats": 2 },
  "technicians": [{ "id": 1, "name": "Bilal", "skills": ["ac", "geyser"], "off": false }],
  "visits": [],
  "to_assign": [],
  "orders_to_pack": [],
  "waiting_chats": []
}
```

- `opens_at` and `closes_at` are the first and last working hour of anyone that day, or `null` when nobody works. `off` is true for someone who doesn't work that day.
- `visits` are that day's, completed ones too, without cancelled ones.
- `to_assign`, `orders_to_pack` and `waiting_chats` don't depend on `date`. `to_assign` holds up to five visits from today on that nobody has, the soonest first, each with `free`: the technicians who can take it.
- `waiting_chats` uses the chat list shape. The others use the request list shape, plus `version`, `area`, `end_at` and `parts` (the products in words).

## 6. Owner: catalogue

### GET `/api/owner/services`

```json
{
  "items": [
    {
      "id": 1,
      "name": "AC service",
      "other_names": ["AC ki safai", "AC wash"],
      "skill": "ac",
      "duration_min": 90,
      "price": 2500,
      "visit_fee": 500,
      "active": true,
      "updated_at": "2026-12-23T09:00:00+05:00"
    }
  ],
  "total": 1
}
```

### GET `/api/owner/products`

```json
{
  "items": [
    {
      "id": 1,
      "name": "Gree remote",
      "other_names": ["AC ka remote"],
      "size": null,
      "price": 1200,
      "stock": 6,
      "active": true,
      "updated_at": "2026-12-23T09:00:00+05:00"
    }
  ],
  "total": 1
}
```

### Add and edit

- `POST` takes every field except `id` and `updated_at`. `PATCH` takes only the fields that change. Both return the saved item.
- To pause an item, send `{ "active": false }`. Nothing is deleted, because old requests still use it.
- To add or take away stock, send `{ "add_stock": 1 }` or `{ "add_stock": -1 }` instead of a new total. An order that arrives at the same moment is then never lost.
- Prices and stock can't be negative. `duration_min` is a multiple of 30, because visits start on the hour or half hour.
- Two services can't have one name. Products can, in different sizes.
- A field that isn't in the example is refused.

## 7. Owner: sign-in, schedule and answers

### POST `/api/auth/login`

```json
{ "email": "owner@example.com", "password": "the-password" }
```

Response `200`, with the session cookie. `/api/auth/me` returns the same body. `role` is `owner` or `staff`.

```json
{ "id": 1, "name": "Owner", "email": "owner@example.com", "role": "owner" }
```

After 5 wrong tries in 15 minutes, return `too_many_requests`. Never say whether the email exists. A session lasts 12 hours, and a new password ends every older one. There is no password reset in this version: run `uv run python -m app.db.add_owner` in `backend/` again.

### Technicians

```json
{
  "id": 1,
  "name": "Bilal",
  "phone": "03000000001",
  "skills": ["ac", "geyser"],
  "areas": ["Hayatabad", "University Town"],
  "active": true
}
```

`GET` returns `items` and `total`. `POST` and `PATCH` work like the catalogue. At least one skill and one area are needed. An area that a technician gets is offered to customers at once.

A technician with a visit ahead can't be paused, or lose the skill or area it needs: `technician_busy`.

### Availability

`GET /api/owner/availability?from=2026-12-21&to=2026-12-26` returns `items` and `total`. `POST` takes this shape without `id`:

```json
{
  "id": 12,
  "technician_id": 2,
  "start_at": "2026-12-24T13:00:00+05:00",
  "end_at": "2026-12-24T18:00:00+05:00",
  "blocked": true
}
```

- `blocked: false` is working time and `blocked: true` is time off. Time off wins if they overlap.
- For a holiday, add one blocked entry for each technician.
- If time off overlaps an assigned visit, return `technician_busy`. Move the visit first. The same for removing working hours.
- Working hours are for one day, and start on the hour or half hour. Time off can last many days.
- Hours that overlap other hours, or time off that overlaps other time off, return `not_allowed_now`. Remove the old entry first.
- `GET` takes up to 62 days, with `from` and `to` included.

### PUT `/api/owner/availability/days`

What the Schedule page uses. Each of these technicians gets these hours, and nothing else, on every day from `first` to `last`. `hours: null` is a day off.

```json
{ "technician_ids": [2], "first": "2026-12-24", "last": "2026-12-24", "hours": { "start": "09:00", "end": "13:00" } }
```

- Everything is saved, or nothing. A visit outside the new hours returns `technician_busy`.
- Sundays are left out, unless `first` and `last` are the same day.
- Time off that lasts longer keeps its other days.
- Returns `items` and `total` for these days, as `GET` does.

### Approved answers

```json
{
  "id": 1,
  "question": "How can I pay?",
  "answer": "Cash to the technician or on delivery.",
  "active": true
}
```

`GET` returns `items` and `total`. `POST` and `PATCH` work like the catalogue.

## 8. Owner: chats

### GET `/api/owner/conversations`

Waiting chats come first, with danger at the top and then whoever has waited longest. The rest are sorted by the newest message. A chat in which the customer never wrote isn't listed. `waiting` counts the chats that need a person.

```json
{
  "items": [
    {
      "id": 11,
      "customer_name": "Sana",
      "last_message": "AC se jalne ki boo aa rahi hai",
      "last_message_at": "2026-12-23T13:06:00+05:00",
      "status": "waiting",
      "handover_reason": "danger",
      "handover_summary": "Possible danger. The customer wrote: AC se jalne ki boo aa rahi hai",
      "waiting_since": "2026-12-23T13:06:00+05:00"
    }
  ],
  "total": 1,
  "waiting": 1
}
```

- `customer_name` is `null` until the customer gives it. `last_message` is the customer's own.
- `status`: `waiting` for a person, `person` (someone took over), `ai`, or `finished` (the AI's chat ended with a booking).
- `handover_reason`: `danger`, `unclear`, `customer_asked`, `unusual_request`, or `null`.
- `handover_summary`: what the AI tells the team, in English, or `null`.

### GET `/api/owner/conversations/{id}`

The list fields above, plus `customer`, `messages` and `requests`: up to five requests from this chat or the same phone number, in the request list shape. It also accepts `?after=`.

### Actions

| Path | Body | Result |
|---|---|---|
| `/take-over` | None | `status` becomes `person` and the AI stays silent. Works at any time |
| `/give-back` | None | `status` becomes `ai`, and the customer's screen goes on where it was |
| `/messages` | `{ "text": "..." }` | Returns `201` and the Message. Only works after take-over |

`take-over` and `give-back` return the chat list shape. If another action is needed first, return `not_allowed_now`.

### POST `/api/owner/assistant/live`

The whole conversation goes along each time, because the server doesn't keep it. The last message is the owner's. `app` says what was shown and what happened to each plan. `page` is what the owner has open: `name` is `home`, `requests`, `chats`, `catalogue` or `schedule`, and `id` the open request or chat, or `null`.

```json
{
  "messages": [{ "sender": "owner", "text": "Send somebody to Rabia, and AC service costs 2,600 now" }],
  "page": { "name": "home", "id": null }
}
```

The answer is one JSON object on each line, as in `/messages/live`. The last one is:

```json
{
  "reply": {
    "text": "This sends Usman, who is free all day, and changes the price.",
    "card": null,
    "plan": {
      "steps": [
        { "do": "assign", "request_id": 5, "technician": "Usman" },
        { "do": "edit_service", "service_id": 1, "price": 2600 }
      ],
      "shown": [
        {
          "do": "assign",
          "title": "Send Usman to Rabia",
          "about": "Rabia Usman",
          "facts": [
            { "name": "Request", "value": "2405, AC gas refill", "before": null },
            { "name": "When", "value": "Thu 24 Dec, 1:30 pm", "before": null }
          ],
          "text": null,
          "skill": "ac",
          "item": "AC gas refill",
          "serious": false
        },
        {
          "do": "edit_service",
          "title": "Change AC service",
          "about": "AC service",
          "facts": [{ "name": "Price", "value": "Rs 2,600", "before": "Rs 2,500" }],
          "text": null,
          "skill": "ac",
          "item": "AC service",
          "serious": false
        }
      ]
    },
    "suggestions": []
  }
}
```

**A plan has done nothing yet.** It was tried out and undone. Show every step with its `facts`, and ask whether it is correct. `before` is what a value replaces, `text` a message to a customer in full, and `serious` a step that can't be taken back.

### POST `/api/owner/assistant/approve`

The owner's yes. Send `steps` and `shown` back unchanged. To leave a step out, leave it out of both.

```json
{ "done": true, "shown": [] }
```

- All steps are saved together, or none.
- `done: false`: something changed meanwhile, so a step would now do something else. Nothing was saved. Show the new `shown` and ask again.
- A step that became impossible returns its usual error, with "Step 2: " in front when there are several.

| Steps | What they do |
|---|---|
| `assign`, `move`, `edit_request`, `pack`, `complete`, `cancel` | The same as the buttons in Requests |
| `message` | Writes to a customer. `then` is `you_answer`, or `ai_goes_on` with an `instruction` for the customers' AI |
| `offer` | Puts a booking or an order into the customer's chat. A missing time or address is asked there. It is booked by the customer's button or a clear yes. `agreed_price` replaces the price of the service |
| `book` | Books at once for a customer who agreed, also without a chat |
| `give_back` | The customers' AI answers again |
| `add_technician`, `edit_technician`, `set_hours` | The team and its hours |
| `add_service`, `edit_service`, `add_product`, `edit_product`, `add_answer`, `edit_answer` | The catalogue |

### POST `/api/owner/voice` and `/api/owner/voice/speech`

The first takes a recording and returns `{ "text": ... }`. The server doesn't keep the assistant's conversation, so it doesn't keep these recordings either. The second takes `{ "text": "Bilal is free at 3." }`, up to 2,000 characters, and returns an MP3. A spoken "yes" to a plan counts like a written one: the owner recorded it and sent it.

### GET `/api/owner/assistant/prepared`

When a chat waits for the owner, or the customer writes again in it, the owner's AI works out the next step in the background. `items` holds a plan for each such chat, with `conversation_id`, `customer_name`, `last_message` and `text`: why it was prepared. It goes when the owner approves it, drops it or answers in the chat.

### Cards

**A card** is what the AI chose to show. The server fills it in, and only the field that `type` names is set:

| `type` | Field | Holds |
|---|---|---|
| `team` | `team` | One day: `date`, `opens_at`, `closes_at`, `people` with their free and booked `parts`, and `to_assign`: visits nobody has, with who is `free` |
| `orders` | `orders` | Orders to pack, as in Today |
| `stock` | `stock` | Products, as in the catalogue |
| `requests` | `requests` | Requests, as in the list |
| `figures` | `figures` | `first`, `last`, `sales`, `completed`, `cancelled`, `best_services` and `best_products` |

## 9. Tools the AI can use

These are Python functions, not web addresses. Each returns `{ "ok": true, "data": ... }` or `{ "ok": false, "error": { "code": "...", "message": "..." } }`.

| Tool | Input | `data` |
|---|---|---|
| `create_draft` | The whole draft: `customer`, `booking`, `order_items` | A Draft, including `missing`. Also `free_times` when a visit has no time yet, or when the time isn't free |
| `check_slots` | `service_id`, `area` (`null` while unknown), `date` | Up to four working days with every free start time |
| `quote` | `service_ids`, `order_items` | Each price, and the exact `total`. Saves nothing |
| `search_help` | `query` | The closest approved answers: payment, warranty, delivery, and safe checks at home for a fault |
| `find_requests` | `phone`, `name`, `reference`, all optional | The requests of this chat. For any other, the phone must match, **and** the name or the reference |
| `propose_change` | `reference`, `phone`, `type`, `new_start_at` | A Change to show the customer. Without a new time, also the `free_times` |
| `hand_to_person` | `reason`, `summary` | `state`. The team reads the summary |
| `reply_to_customer` | `text`, `show`, `ids`, `suggestions`, `open_question` | Ends the turn. `show` is the live part: `nothing`, `times`, `details_form`, `products`, `services`, `summary`, `booking` or `change`. `ids` says which products or services |

- The AI doesn't search the catalogue: every service and product, with its price and stock, is in its instructions.
- `create_draft` always sends the whole draft. The server updates the open draft in that chat instead of making another.
- No tool accepts a price, a discount or a total.
- **The AI has no confirm tool.** Only the customer's buttons can call the confirm endpoints. The one exception is an offer the owner sent: a clear yes to it, such as "Ji theek hai", books it. Code decides what a clear yes is, not the AI.
- After 5 wrong lookups in an hour, for a chat or a phone number, `find_requests` and `propose_change` answer `too_many_requests`. Reference numbers follow each other and names are common, so both are easy to guess.
- A name may be spelled in another way or be shorter: "Ahmad" finds "Ahmed Khan". A family name alone doesn't. The answer never says which part was wrong, and never holds the address.
- The server adds the conversation ID itself. The AI can't choose it.

### The owner's AI

| Tool | Input | What the AI gets |
|---|---|---|
| `get_day` | `date` | Visits, who is free when, who can take the visits nobody has, orders to pack, waiting chats |
| `find_requests` | `step`, `search` | Matching requests |
| `get_request` | `request_id` | Everything about one request, and who is free for it |
| `list_chats` | | The newest chats, and why one waits |
| `read_chat` | `conversation_id` | Its last 30 messages, the customer's details and requests |
| `get_figures` | `first`, `last` | Sales, cancellations, best services and products, chats |
| `get_setup` | | Technicians, services, products and answers, also what is paused |
| `get_schedule` | `first`, `last` | Every technician's hours on each day |
| `find_times` | `service_id`, `area`, `date` | Every free start time |
| `prepare_plan` | `steps`, up to 15 | What each step would do, or why it can't be done |
| `reply_to_owner` | `text`, `show` with `day`, `first`, `last` or `ids`, `suggestions` | Ends the turn. `show` is the card: `team`, `orders`, `stock`, `requests`, `figures` or `nothing` |

No tool changes anything. A plan shows facts from the database, never the AI's words, except the text of a message and the instruction for the customers' AI.

## 10. When is a time free?

New visits start without a technician, so counting only assigned visits would allow double booking. Use this rule:

1. Find technicians who are active, have the skill, cover the area and work for the whole visit.
2. Remove those already assigned to an overlapping visit.
3. Count overlapping confirmed visits that have no technician yet.
4. The time is free only if step 1 and 2 leave **more** technicians than step 3 counts.

The visit must also **end** within working hours. With a 6:00 pm finish, a 90-minute visit can start at 4:30 pm at the latest.

The times offered are one visit apart, from opening time: 9:00, 10:30, 12:00 and so on. A customer may also name any whole or half hour that is free.

Two visits overlap when `start_a < end_b` and `start_b < end_a`. Confirm inside `transaction(db, lock=True)`, so two confirmations can't run together.

## 11. Columns to add to the database

PLANNER.md doesn't have these yet:

| Table | Add | When |
|---|---|---|
| `services` | `skill`, `updated_at` | Sun |
| `products` | `updated_at` | Sun |
| `requests` | `version`, `order_status` | Sun |
| `conversations` | `token_hash`, `state`, `handover_reason`, `handover_summary` | Sun |
| `messages` | `client_message_id` (unique in each chat), `response` (the JSON reply, for a repeated ID) | Sun |
| `bookings` | `price`, `visit_fee` (as shown to the customer, to notice `price_changed`) | Sun |
| New table `changes` | `id`, `request_id`, `conversation_id`, `type`, `new_start_at`, `request_version`, `confirmed_at` | Sun |
| `messages` | `voice`, `recording_id` | Voice |
| New table `recordings` | `id`, `conversation_id`, `kind`, `sound`, `text` | Voice |

The full tables are in `backend/app/db/models.py`.

## 12. Which screen uses what

| Screen | Endpoints |
|---|---|
| Customer chat | Catalogue, conversations, messages, handover, draft confirm, change confirm |
| Requests | Request list and detail, technicians, assign, edit, status, pack |
| Catalogue | Services, products, FAQs, add and edit |
| Sign in | Login, logout, me |
| Home | Today, and the endpoints of its buttons |
| Assistant, on every page of the dashboard | Assistant live, approve and prepared, and the endpoints of its cards |
| Chats | Owner conversations and actions |
| Schedule | Technicians, availability |
| Booking without the AI (`/form`) | The same as the customer chat, with taps alone |
