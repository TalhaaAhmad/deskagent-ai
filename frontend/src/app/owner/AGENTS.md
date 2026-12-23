# Today: `/owner`

The owner's first screen: today's visits for each technician, chats that need a person, and orders to pack.

- **Design:** `owner-today` in `docs/design/`
- **Contract:** `docs/API.md`, section 5, "today"

## API

| When | Function | Send | Get back |
|---|---|---|---|
| Opening | `owner.today("2026-12-23")` | The date | See below |
| Mark packed | `owner.pack(id, version)` | `version` | The full Request |

```json
{
  "date": "2026-12-23",
  "counts": { "visits": 8, "unassigned": 1, "orders_to_pack": 3, "waiting_chats": 2 },
  "visits": [],
  "orders_to_pack": [],
  "waiting_chats": []
}
```

`visits` and `orders_to_pack` hold the request list shape. `waiting_chats` holds the chat list shape.

**Gaps to settle with Talha and Isam first.** The request list shape has no `end_at` or `area`, which the timeline needs, and no `version`, which Mark packed needs. Either add them in `docs/API.md`, or load the full Request with `owner.request(id)`.

## What the page does

- A timeline from 9 am to 6 pm, with one row for each technician and a "Not assigned" row.
- Each visit opens `/owner/requests`. Each chat opens `/owner/chats`.
- Danger chats come first, in the danger colour.
- After Mark packed, load the page again so the counts are right.

## `layout.js`, shared by every owner page

It shows the menu. When login is built, it also:

- calls `auth.me()`, and goes to `/login` after `not_signed_in`
- adds the **Sign out** button, which calls `auth.logout()` and goes to `/login`

## Done when

- [ ] The numbers match the lists
- [ ] A day with no visits says so
