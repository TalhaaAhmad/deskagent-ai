# Catalogue: `/owner/catalogue`

The services and products the AI may offer, with prices and stock, and the answers it may give. The owner adds, edits and pauses them here. **Copy how it works for a new page.**

- **Design:** `owner-catalogue.html` and its picture in `docs/design/`
- **Contract:** `docs/API.md`, sections 6 and 7

## API

| When | Function | Send | Get back | Built |
|---|---|---|---|---|
| Opening | `owner.services()`, `owner.products()` | | `items`, `total` | Yes |
| Add | `owner.addService(service)`, `owner.addProduct(product)` | Every field except `id` and `updated_at` | The saved item | Yes |
| Edit or pause | `owner.editService(id, changes)`, `owner.editProduct(id, changes)` | Only what changed | The saved item | Yes |
| Answers | `owner.faqs()`, `owner.addFaq(faq)`, `owner.editFaq(id, changes)` | | The same shapes as above | Yes |
| + and - | `owner.editProduct(id, { add_stock: 1 })` | Never a new total | The saved item | Yes |

```json
{ "id": 1, "name": "AC service", "other_names": ["AC ki safai", "AC wash"], "skill": "ac", "duration_min": 90, "price": 2500, "visit_fee": 500, "active": true, "updated_at": "2026-12-23T09:00:00+05:00" }
```

```json
{ "id": 1, "name": "Gree remote", "other_names": ["AC ka remote"], "size": null, "price": 1200, "stock": 6, "active": true, "updated_at": "2026-12-23T09:00:00+05:00" }
```

## How it works

A form opens beside the list, and on a phone or tablet in its place (`Split.js`). The forms are in `src/components/owner/CatalogueForms.js`, and `EditForm.js` holds what all the dashboard's forms share.

## Rules

- "Words customers use" is one text box. Split it at commas to make `other_names`, and drop empty parts.
- Send numbers as numbers, never as text such as `"2,500"`.
- `skill` is `ac`, `geyser`, `plumbing` or `electrical`.
- Pausing sends `{ "active": false }`. There is no delete.
- An empty size is `null`.

## Done when

- [x] A new price is what the AI quotes in the next chat
- [x] A paused item is no longer offered
- [x] A negative price or stock shows a message beside the field
