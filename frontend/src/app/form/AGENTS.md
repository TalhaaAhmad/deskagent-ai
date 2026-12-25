# Backup form: `/form`

Books a visit or an order without the AI. The chat links here after `ai_unavailable`.

- **Design:** `backup-form` in `docs/design/`
- **Contract:** `docs/API.md`, section 4, "Backup form"

## What the page does

1. Load the services and products.
2. When a service and an area are chosen, load the free days and times.
3. **Check request** creates a draft in the chat this browser already has, or in a new one with channel `form`, and shows the slip. So the customer finds the booking in the chat later.
4. **Confirm** works exactly as it does in the chat.

## API

| When | Function | Send | Get back |
|---|---|---|---|
| Opening | `customer.catalogue()` | | `services`, `products` |
| Service and area chosen | `customer.slots(serviceId, area, date)` | `date` only for later days | `days`, as in the chat |
| Check request, without a chat yet | `customer.startChat("form")` | | `id`, `token` |
| Check request | `customer.createDraft(chat, draft)` | See below | A Draft |
| Confirm | `customer.confirmDraft(chat, draft.id, draft.version)` | | `message`, `state`, `request` |

```json
{
  "customer": { "name": "Ahmed", "phone": "03000000000", "area": "Hayatabad", "address": "House 14, Street 6, Hayatabad Phase 3" },
  "booking": { "service_id": 1, "start_at": "2026-12-24T10:00:00+05:00", "problem": "" },
  "order_items": [{ "product_id": 1, "quantity": 1 }]
}
```

Send `booking: null` for an order only, or `order_items: []` for a visit only. One of them is required.

## Rules

- Show only products with `in_stock: true`.
- Show the total from the draft. Never add it up here.
- `invalid_input` puts each message beside its field, using `error.fields`.
- After `slot_taken`, load the free times again and keep everything else the customer typed.
- Changing the service, area or date clears the chosen time.
- `?chat=off` shows that the chat isn't working. The chat adds it to its link.

## Done when

- [x] It saves a request while the AI is off
- [x] A visit only, an order only and both together all work
