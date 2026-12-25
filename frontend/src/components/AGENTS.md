# Components

Pieces that more than one page uses, or that keep a page file short.

| Folder | Holds |
|---|---|
| `ui/` | `Button`, `Field`, `SearchField`, `Chip`, `Icon`, `KindBadge`, `TechnicianPicture` and `NotBuilt` |
| `owner/` | `SignedInOnly`, `OwnerNav`, `PageHeader`, `ItemTable`, `RequestPanel`, `DayTimeline`, and for Chats: `ChatList`, `ChatThread`, `CustomerCard`, `Avatar` |
| `chat/` | One component for each step of the chat: `Welcome`, `DetailsForm`, `TimePicker`, `Summary`, `Confirmed`. The parts around them: `ChatHeader`, `MessageBubble`, `Card`, `Composer` |

```jsx
<Button look="fill" onClick={save} disabled={saving}>Save</Button>

<Field label="Phone" type="tel" value={phone} onChange={...} error={error?.fields.phone} />

<Chip tone="warn">Assign technician</Chip>

<KindBadge kind="ac" />   // the coloured square of a skill. Without kind it is a product
```

- `Button` looks: `fill` for the main action, `soft` and `line`.
- `Chip` tones: `warn`, `good`, `part`, `off`. The words must make sense without the colour.
- `Icon` is decoration. Give an icon button its own `aria-label`.

## Rules

- A component gets its data from props. Pages call `src/lib/api.js`. `OwnerNav` and `RequestPanel` do too, because they load their own data.
- The backup form can use `DetailsForm`, `TimePicker` and `Summary` from the chat. Don't build them again.
- Add `"use client"` only to a file that uses state, effects or browser features.
- Check that a component doesn't already exist before making one.
