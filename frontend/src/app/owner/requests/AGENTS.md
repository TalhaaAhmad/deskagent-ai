# Requests: `/owner/requests`

Every booking and order, with one open beside the list. The owner assigns technicians, packs orders, and edits, completes or cancels requests.

- **Design:** `owner-requests.html` and its picture in `docs/design/`
- **Contract:** `docs/API.md`, sections 3 and 5

## API

| When | Function | Send | Get back |
|---|---|---|---|
| Opening, filtering, searching | `owner.requests({ step, search })` | Only the filters in use | `items`, `total`, `counts` |
| Opening one | `owner.request(id)` | | The full Request |
| Technician list | `owner.freeTechnicians(id)` | | `items` of `id`, `name` |
| Assign | `owner.assign(id, technicianId, version)` | `null` removes the technician | The full Request |
| Edit | `owner.editRequest(id, { version, ...changes })` | Only what changed | The full Request |
| Complete or cancel | `owner.setStatus(id, "completed", version)` | `completed` or `cancelled` | The full Request |
| Mark packed | `owner.pack(id, version)` | | The full Request |

One row of the list:

```json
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
```

## What the page shows

The server works out `next_step`. The list, the filters and the main button all follow it.

| `next_step` | Filter | In the list | Main button |
|---|---|---|---|
| `assign` | Needs you | No technician | Send, with the chosen name |
| `pack` | Needs you | To pack | Mark packed |
| `finish` | Going ahead | Who is going | Mark finished |
| `done` | Finished | Finished or Cancelled | None |

**Needs you** sends `step=you`, which is `assign` and `pack` together. The open request is beside the list on a computer (`Split.js`), and takes its place on a smaller screen.

**Cancel request** asks once more in the same card. After a change, send the `OWNER_CHANGED` event so the menu counts again.

**Edit** opens `src/components/owner/RequestForm.js` in the same place. It can change `start_at`, `address`, `phone`, `problem` and `order_items`. `order_items` replaces the whole list. Only what changed is sent.

## Errors

| Code | Do this |
|---|---|
| `request_changed` | Someone else edited it. Load it again and ask the owner to repeat the change |
| `technician_busy` | Show the message and load the technician list again |
| `slot_taken`, `out_of_stock` | Show the message and keep the form open |
| `not_allowed_now` | Show the message and load the request again |

## Rules

- Always send the `version` from the Request on screen, and keep the new one from each response.
- Ask before cancelling. Cancelling frees the time and returns stock that isn't packed.
- After an edit, the technician may be gone, because they were busy at the new time.

## Done when

- [x] A request confirmed in the chat appears here
- [x] Each button updates both the open request and its row
- [x] Two windows editing the same request can't overwrite each other
