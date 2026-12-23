# Catalogue: `/owner/catalogue`

The services and products the AI may offer, with prices and stock. **The list is finished, so copy how it works.** Adding, editing and pausing are still to build.

- **Design:** `owner-catalogue`, `owner-service-form`, `owner-product-form` in `docs/design/`
- **Contract:** `docs/API.md`, section 6

## API

| When | Function | Send | Get back | Built |
|---|---|---|---|---|
| Opening | `owner.services()`, `owner.products()` | | `items`, `total` | Yes |
| Add | `owner.addService(service)`, `owner.addProduct(product)` | Every field except `id` and `updated_at` | The saved item | |
| Edit or pause | `owner.editService(id, changes)`, `owner.editProduct(id, changes)` | Only what changed | The saved item | |

```json
{ "id": 1, "name": "AC service", "other_names": ["AC ki safai", "AC wash"], "skill": "ac", "duration_min": 90, "price": 2500, "visit_fee": 500, "active": true, "updated_at": "2026-12-23T09:00:00+05:00" }
```

```json
{ "id": 1, "name": "Gree remote", "other_names": ["AC ka remote"], "size": null, "price": 1200, "stock": 6, "active": true, "updated_at": "2026-12-23T09:00:00+05:00" }
```

## What to build next

1. **Add service** and **Add product** buttons beside each heading.
2. Item names become buttons that open the same form, filled in.
3. The forms open inside this page and live in `src/components/owner/`.

## Rules

- "Customers also say" is one text box. Split it at commas to make `other_names`, and drop empty parts.
- Send numbers as numbers, never as text such as `"2,500"`.
- `skill` is `ac`, `geyser`, `plumbing` or `electrical`.
- Pausing sends `{ "active": false }`. There is no delete.
- An empty size is `null`.

## Done when

- [ ] A new price is what the AI quotes in the next chat
- [ ] A paused item is no longer offered
- [ ] A negative price or stock shows a message beside the field
