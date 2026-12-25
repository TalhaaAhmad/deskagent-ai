# Assistant: `/owner/assistant`

The owner asks about the business in English or Roman Urdu, and the AI prepares the work as buttons.

- **Design:** none in `docs/design/`. It follows the Chats page
- **Contract:** `docs/API.md`, section 8, "assistant"

| When | Function | Send | Get back |
|---|---|---|---|
| Ask | `owner.ask(messages, onStep)` | The conversation so far | `text`, `actions`, `suggestions` |
| A button | See `KINDS` in `components/owner/ActionCard.js` | | The dashboard's own endpoints |

- Nothing happens before a button is pressed. A failed one shows why, and can be pressed again.
- The next question tells the AI what was pressed and whether it worked.
- The conversation is only in the page, so it is gone after a refresh or signing out.
