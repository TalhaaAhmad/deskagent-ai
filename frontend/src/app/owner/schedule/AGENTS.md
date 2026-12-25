# Schedule: `/owner/schedule`

Technicians, their hours and time off for the week, and the answers the AI may give.

- **Design:** `owner-schedule`, `owner-technician-form`, `owner-time-form`, `owner-answer-form` in `docs/design/`
- **Contract:** `docs/API.md`, section 7

## API

| When | Function | Send | Get back |
|---|---|---|---|
| Opening | `owner.technicians()` | | `items`, `total` |
| Opening, changing week | `owner.availability(from, to)` | Two dates | `items`, `total` |
| Opening | `owner.faqs()` | | `items`, `total` |
| Add or edit a technician | `owner.addTechnician(t)`, `owner.editTechnician(id, changes)` | | The saved technician |
| Add hours or time off | `owner.addAvailability(entry)` | One technician at a time | The saved entry |
| Remove hours or time off | `owner.removeAvailability(id)` | | Nothing (`204`) |
| Add or edit an answer | `owner.addFaq(faq)`, `owner.editFaq(id, changes)` | | The saved answer |

```json
{ "id": 1, "name": "Bilal", "phone": "03000000011", "skills": ["ac", "geyser"], "areas": ["Hayatabad", "University Town"], "active": true }
```

```json
{ "id": 12, "technician_id": 2, "start_at": "2026-12-24T13:00:00+05:00", "end_at": "2026-12-24T18:00:00+05:00", "blocked": true }
```

```json
{ "id": 1, "question": "How can I pay?", "answer": "Cash to the technician or on delivery.", "active": true }
```

## What the page shows

- A table with one row for each technician and one column for each day, Monday to Saturday. Sunday appears when somebody works then. Arrows go to other weeks.
- A name opens the technician's form, and a day opens the form for hours and time off.
- Each cell is working hours minus time off: "9 to 6", "9 to 1" or "Off". Show "Closed" when everyone is off.
- A list of time off, with Remove.
- The answers. Each question opens its form.

The forms are in `src/components/owner/ScheduleForms.js`, and the calculations with their tests in `src/lib/schedule.js`.

## Rules

- `blocked: true` is time off and `blocked: false` is working hours. Time off wins when they overlap.
- "Everyone" sends one entry for each technician, and working hours one for each day. If one fails, say which, and don't send the others again.
- After adding a technician, the form for working hours opens. Without hours nobody can book them.
- An entry can't be edited. Remove it and add a new one.
- `technician_busy` means a visit is already assigned in that time. Tell the owner to move the visit first.
- Always send times with `+05:00`.

## Done when

- [x] Time off disappears from the times the chat offers
- [x] An answer that is switched off is no longer used by the AI
