# Services: the business rules

Owner: Isam. Talha writes the routes and AI tools that call these functions. Talha also writes `faqs.py` and the owner's part of `conversations.py`: the chat list, take-over, give-back and replies.

Bookings, orders, prices and stock are decided here and nowhere else. Routes and AI tools both call these functions, so the rules are the same for both.

Every function takes `db`, a SQLAlchemy session, first and returns plain dictionaries in the shapes of `docs/API.md`. Only `catalogue.py` exists today; the function names below are the plan for the rest. Tell Talha before changing a name, an input or an error, because the routes depend on them.

## `catalogue.py`: services and products

| Function | Returns | Used by | Built |
|---|---|---|---|
| `list_services(db, limit, offset)` | `items`, `total` | GET `/api/owner/services` | Yes |
| `list_products(db, limit, offset)` | `items`, `total` | GET `/api/owner/products` | Yes |
| `search(db, query, kind)` | `id`, `name`, `kind`, `size` | The `search_catalog` tool | Yes |
| `get_price(db, kind, id)` | `price`, `visit_fee` | The `get_price` tool | |
| `add_...`, `edit_...` | The saved item | POST and PATCH | |

Pause an item with `active = 0`. Never delete one, because old requests still use it. Set `updated_at` on every edit.

## `slots.py`: free times

`free_slots(db, service_id, area, date)` returns a list of `start_at` and `end_at`. A time is free when:

1. Take the technicians who are active, have the skill, cover the area and work for the **whole** visit. Time off wins over working hours.
2. Remove those already assigned to an overlapping confirmed visit.
3. Count the overlapping confirmed visits that have no technician yet.
4. The time is free only if step 2 leaves **more** technicians than step 3 counts.

Two visits overlap when `start_a < end_b` and `start_b < end_a`. The visit must end within working hours, so with a 6:00 pm finish a 90-minute visit starts at 4:30 pm at the latest.

`free_technicians(db, request_id)` returns `id` and `name` for the owner's Assign list.

## `stock.py`: product stock

| Function | Does |
|---|---|
| `check(db, product_id, quantity)` | Returns `available` and `stock` |
| `take(db, items)` | Reduces stock, or raises `out_of_stock`. Call it inside the locked transaction |
| `put_back(db, items)` | Returns stock after a cancellation, if the order isn't packed |

## `requests.py`: drafts and requests

A draft is a row in `requests` with status `draft`, so `draft.id` becomes `request.id`.

| Function | Does | Errors |
|---|---|---|
| `save_draft(db, conversation_id, draft)` | Creates or replaces the chat's open draft, adds 1 to `version`, works out `total` and `missing` | `invalid_input` |
| `confirm(db, draft_id, version)` | Makes the draft final | See below |
| `list_requests(db, filters)`, `get_request(db, id)` | For the owner. Drafts are never listed | `not_found` |
| `assign(db, id, technician_id, version)` | Sets or removes the technician | `technician_busy`, `request_changed`, `not_allowed_now` |
| `edit(db, id, version, changes)` | Changes time, address, phone, problem or items | `slot_taken`, `out_of_stock`, `request_changed`, `not_allowed_now` |
| `set_status(db, id, status, version)` | `completed` or `cancelled` | `request_changed`, `not_allowed_now` |
| `pack(db, id, version)` | Sets `order_status` to `packed` | `request_changed`, `not_allowed_now` |

`total` = service price + visit fee + every `quantity * unit_price`.

**`confirm` runs in one `transaction(db, lock=True)`, in this order:**

1. Already confirmed? Return the same request.
2. Wrong version: `draft_changed`. Something missing: `draft_incomplete`.
3. Compare saved prices with today's: `price_changed`.
4. Check the time again: `slot_taken`.
5. Take the stock: `out_of_stock`.
6. Set the status, the reference and `confirmed_at`.

If any step fails, nothing is saved.

`assign`, `edit`, `set_status` and confirming a change need `lock=True` too. Cancelling also clears the booking's `technician_id`, so the time is free again.

`needs` is worked out, never stored: `technician` when a visit has none, and `packing` when `order_status` is `to_pack`. It is `[]` for completed and cancelled requests.

## Other files to create

| File | Holds |
|---|---|
| `changes.py` | Finding a request by reference **and** phone, then rescheduling or cancelling it. Limit failed lookups |
| `conversations.py` | Chats, messages, handover, take-over. Store only a hash of the chat token |
| `schedule.py` | Technicians, working hours and time off. Refuse time off that overlaps an assigned visit |
| `faqs.py` | Approved answers |
| `today.py` | Counts and lists for the Today screen |

## Tests every rule needs

- Two confirmations of the same last slot: one succeeds, one gets `slot_taken`.
- Two orders for the last item: one succeeds, one gets `out_of_stock`, and stock is 0.
- Confirming twice returns one request and takes stock once.
