# Components

Pieces that more than one page uses, or that keep a page file short.

| Folder | Holds |
|---|---|
| `ui/` | Small parts for every page: `Button`, `IconButton`, `Pill`, `Field`, `SearchField`, `Choice`, `Switch`, `AskBox` (with a microphone), `VoiceNote` (a voice message to play), `Bars`, `Panel`, `Dot`, `Drawing`, `Icon`, `Logo` |
| `chat/` | The customer's chat. `ChatView` puts it together, and each live part has its own file: `Services`, `Products`, `Times`, `Details`, `Summary`, `Booking`, `Change`, `Help` |
| `owner/` | The dashboard. `OwnerNav`, `PageHeader`, `Tabs`, `ItemTable`, `Split` and `EditForm` are for every page. The others belong to one page, and its `AGENTS.md` names them |

```jsx
<Button look="fill" onClick={save} disabled={saving}>Save</Button>

<Field label="Phone" type="tel" value={phone} onChange={...} error={error?.fields.phone} />

<Dot tone="warn">No technician</Dot>

<Drawing skill="ac" name="AC gas refill" size={48} />   // a product has no skill, and its name decides
```

- `Button` looks: `fill` for the one main action, `line` for another choice, `text` for a quiet one.
- `Dot` tones: `warn`, `good`, `idle`. The words must make sense without the colour.
- `Choice` is a button that stays chosen. `Check` is the same inside a form, and `Choices` puts a name above them.
- `Split` shows a list with the open item beside it. On a phone or tablet the open item takes the list's place.
- `Icon` and `Drawing` are decoration. Give an icon button its own words with `label`.

## Rules

- A component gets its data from props. Pages call `src/lib/api.js`. Parts that load or save something of their own do too, such as `OwnerNav`, `RequestPanel` and `Assistant`.
- Add `"use client"` only to a file that uses state, effects or browser features.
- Check that a component doesn't already exist before making one.
