# Services: the business rules

Owner: Isam. Talha writes the routes and AI tools that call these functions.

Bookings, orders, prices and stock are decided here and nowhere else. Routes and AI tools both call these functions, so the rules are the same for both.

Every function takes `db`, a SQLAlchemy session, first and returns plain dictionaries in the shapes of `docs/API.md`. `catalogue.py`, `slots.py`, `stock.py`, `requests.py`, `conversations.py`, `inbox.py`, `accounts.py`, `today.py`, `changes.py`, `reference.py`, `guide.py`, `schedule.py` and `rows.py` hold them. Tell Talha before changing a name, an input or an error, because the routes depend on them.

## `catalogue.py`: services and products

| Function | Returns | Used by | Built |
|---|---|---|---|
| `list_services(db, limit, offset)` | `items`, `total` | GET `/api/owner/services` | Yes |
| `list_products(db, limit, offset)` | `items`, `total` | GET `/api/owner/products` | Yes |
| `for_customers(db)` | `services`, `products`, `areas` | GET `/api/catalogue` | Yes |
| `save_service`, `save_product(db, values, id=None)` | The saved item. Without an id it adds one | POST and PATCH | Yes |

Pause an item with `active = false`. Never delete one, because old requests still use it. Call `reference.forget()` after every edit, because the catalogue is kept in memory. `rows.py` holds what all these small tables share.

## `slots.py`: free times

`free_slots(db, service_id, area, day)` returns a list of `start_at` and `end_at`, one visit apart from opening time. `next_free_days` returns the first day that has any and the working days after it, for the customer's day picker. A customer may also name any whole or half hour, and `check_free` checks it. A time is free when:

1. Take the technicians who are active, have the skill, cover the area and work for the **whole** visit. Time off wins over working hours.
2. Remove those already assigned to an overlapping confirmed or completed visit.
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
| `save_draft(db, conversation_id, draft)` | Creates or replaces the chat's open draft, adds 1 to `version`, works out `total` and `missing`. Details that changed must be checked by the customer again | `invalid_input` |
| `set_details`, `set_quantity`, `choose_time` | What the customer taps. Each one saves the draft again | `invalid_input`, `out_of_stock`, `slot_taken` |
| `details_are_right(db, conversation_id)` | A clear yes under the filled-in form | |
| `confirm(db, draft_id, version)` | Makes the draft final | See below |
| `list_requests(db, step, search)`, `get_request(db, id)` | For the owner. Drafts are never listed | `not_found` |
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

## Other files

| File | Holds |
|---|---|
| `addresses.py` | Correcting misspelled address words, such as "strat" and "numbar". Built |
| `changes.py` | Finding a request by phone **and** name or reference, then moving or cancelling it. Limits failed lookups. Built |
| `reference.py` | The catalogue, areas and help guide, kept in memory for the AI. Saving never trusts it. Built |
| `figures.py` | Sales and other numbers over some days, for the owner's AI. Built |
| `guide.py` | Searching the help guide, which is the `faqs` table, and saving an answer. Built |
| `conversations.py` | The customer's side of a chat: messages, the screen's state, handover. Built |
| `recordings.py` | The sound of voice messages: the customers' recordings and the AI's answers. Built |
| `accounts.py` | Passwords, signing in and the session token. Built |
| `inbox.py` | The owner's side: the list, take-over, give-back and replies. Built |
| `schedule.py` | Technicians, working hours and time off. Nothing may be removed that an assigned visit needs. Built |
| `rows.py` | Listing, adding and editing rows of the small tables. Built |
| `today.py` | Everything on the Today screen. Built |

## Tests every rule needs

- Two confirmations of the same last slot: one succeeds, one gets `slot_taken`.
- Two orders for the last item: one succeeds, one gets `out_of_stock`, and stock is 0.
- Confirming twice returns one request and takes stock once.
