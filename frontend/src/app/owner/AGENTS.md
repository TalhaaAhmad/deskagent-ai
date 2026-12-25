# Home: `/owner`

What the owner sees first: the day in one sentence, a box to ask the AI, what needs the owner, and the visits. The owner's AI answers here with live cards. This is the dashboard's generative UI: the AI picks a card, and the server fills it in.

- **Design:** `owner-home.html`, `owner-home-phone.html` and their pictures in `docs/design/`
- **Contract:** `docs/API.md`, sections 5 and 8

| Part | File in `src/components/owner/` |
|---|---|
| The box, the questions to tap and the newest answer | `Ask.js` |
| Cards under an answer: the team's day, orders, stock, requests, sales | `AnswerCards.js` |
| One prepared action: assign, move, pack, finish, cancel, reply | `ActionCard.js` |
| The visits: a timeline, and a list on a phone | `DayTimeline.js`, with `src/lib/day.js` and its tests |

## API

| When | Function | Get back |
|---|---|---|
| Opening, every 15 seconds, after a change | `owner.today()`, and `owner.today(date)` for another day of visits | The day |
| Asking | `owner.ask(messages, onStep)` | `text`, `card`, `actions`, `suggestions` |
| A button | `owner.assign`, `owner.pack`, `owner.editRequest`, ... | The changed item |

## Rules

- Nothing the AI prepares happens before its button is pressed. The button calls the same endpoint as the rest of the dashboard.
- The browser sends the conversation, with what was shown and which buttons were pressed. It is gone when the answer is closed or the page is left.
- After a change, send the `OWNER_CHANGED` event. Home and the menu then look again.
- Danger comes first, with the main button.
