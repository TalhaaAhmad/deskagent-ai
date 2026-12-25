# Today: `/owner`

The owner's first screen: today's visits for each technician, chats that need a person, and orders to pack.

- **Design:** `owner-today` in `docs/design/`
- **Contract:** `docs/API.md`, section 5, "today"

## API

| When | Function | Send | Get back |
|---|---|---|---|
| Opening, and every 15 seconds | `owner.today(date)` | The date, or `null` for today | See `docs/API.md` |
| Assign, and Undo | `owner.assign(id, technicianId, version)` | `null` for Undo | The full Request |
| Packed | `owner.pack(id, version)` | `version` | The full Request |

## What the page does

- A danger chat has a red banner of its own. Other waiting chats are under "To do next".
- `DayTimeline` has a row for each technician and one for visits nobody has. Visits that overlap get lines below each other. A red line shows the time now.
- "To do next" also has visits on the coming days that need a technician. **Assign** picks the first free one. To choose another, open the request.
- The arrows show other days. Everything below the timeline stays the same, because it waits for the owner whatever the day.

## `layout.js`, shared by every owner page

It shows the menu, and lets only signed-in people in:

- `SignedInOnly` calls `auth.me()`, and goes to `/login` after `not_signed_in`. `src/lib/api.js` does the same when a session ends
- **Sign out** calls `auth.logout()` and goes to `/login`

## Done when

- [x] The numbers match the lists
- [x] A day with no visits says so
