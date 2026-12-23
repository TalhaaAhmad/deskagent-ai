# Components

Pieces that more than one page uses, or that keep a page file short.

| Folder | Holds |
|---|---|
| `ui/` | `Button`, `Field`, `StatusDot` and `NotBuilt`. They know nothing about DeskAgent |
| `owner/` | `OwnerNav`, `ItemTable`, and later the dashboard's forms |
| `chat/` (to create) | `MessageBubble`, `SlotButtons`, `RequestSlip` |

```jsx
<Button look="fill" onClick={save} disabled={saving}>Save</Button>

<Field label="Phone" type="tel" value={phone} onChange={...} error={error?.fields.phone} />

<StatusDot dot="todo">To assign</StatusDot>
```

- `Button` looks: `fill`, `line`, `danger`, `dangerLine`.
- `StatusDot` dots: `ok`, `todo`, `done`, `off`. The words must make sense without the dot.

## Rules

- A component gets its data from props. Only pages call `src/lib/api.js`.
- `RequestSlip` is used by the chat, the backup form and Requests. Build it once.
- Add `"use client"` only to a file that uses state, effects or browser features.
- Check that a component doesn't already exist before making one.
