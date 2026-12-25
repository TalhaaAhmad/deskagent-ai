# Schedule: `/owner/schedule`

Technicians and their hours for the week. The AI's answers are in the Catalogue.

- **Design:** `owner-schedule.html` and its picture in `docs/design/`
- **Contract:** `docs/API.md`, section 7

## API

| When | Function | Send | Get back |
|---|---|---|---|
| Opening | `owner.technicians()` | | `items`, `total` |
| Opening, changing week | `owner.availability(from, to)` | Two dates | `items`, `total` |
| Add or edit a technician | `owner.addTechnician(t)`, `owner.editTechnician(id, changes)` | | The saved technician |
| Change the hours of days | `owner.setDays({ technician_ids, first, last, hours })` | `hours` is `{ start, end }`, or `null` for a day off | The entries of those days |

```json
{ "id": 1, "name": "Bilal", "phone": "03000000011", "skills": ["ac", "geyser"], "areas": ["Hayatabad", "University Town"], "active": true }
```

```json
{ "id": 12, "technician_id": 2, "start_at": "2026-12-24T13:00:00+05:00", "end_at": "2026-12-24T18:00:00+05:00", "blocked": true }
```

## What the page shows

- A row for each technician and a box for each day, Monday to Saturday. Sunday appears when somebody works then. Arrows go to other weeks.
- A phone shows one day of everybody, with the days of the week above it.
- Each box is working hours minus time off: "9 to 6", "9 to 1" or "Off". Its grey part is when the technician works.
- A box opens the hours of that day, and a name opens the technician, beside the table (`Split.js`).

The forms are in `src/components/owner/ScheduleForms.js`, and the calculations with their tests in `src/lib/schedule.js`.

## Rules

- `blocked: true` is time off and `blocked: false` is working hours. Time off wins when they overlap.
- The page sets whole days with one request. The server saves everything or nothing, so "Everyone" can't stop halfway.
- After adding a technician, the hours open for four weeks. Without hours nobody can book them.
- `technician_busy` means a visit is assigned outside the new hours. Tell the owner to move the visit first.

## Done when

- [x] Time off disappears from the times the chat offers
