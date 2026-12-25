# Home: `/owner`

What the owner sees first: the day in one sentence, what needs the owner, and the visits.

The assistant is on **every** page of the dashboard: a button in the corner opens its chat. In an open chat of a customer the button stands in the header, because the corner is taken. The design still has a box to ask in on Home. The button replaced it.

- **Design:** `owner-home.html`, `owner-home-phone.html` and their pictures in `docs/design/`
- **Contract:** `docs/API.md`, sections 5 and 8

| Part | File in `src/components/owner/` |
|---|---|
| The assistant: button, chat window, and `useAssistant()` for the pages | `Assistant.js`, with `src/lib/assistant.js` and its tests |
| "Is this correct?": the steps of a plan with their facts | `PlanCard.js` |
| Cards under an answer: the team's day, orders, stock, requests, sales | `AnswerCards.js` |
| The visits: a timeline, and a list on a phone | `DayTimeline.js`, with `src/lib/day.js` and its tests |

## API

| When | Function | Get back |
|---|---|---|
| Opening Home, every 15 seconds, after a change | `owner.today()`, and `owner.today(date)` for another day of visits | The day |
| Asking | `owner.ask(messages, page, onStep)` | `text`, `card`, `plan`, `suggestions` |
| The owner's yes | `owner.approve(plan)` | `done`, and `shown` |
| Every 15 seconds, on every page | `owner.prepared()` | Plans that are ready for waiting chats |

## Rules

- Nothing happens before the owner's yes: the button, or clear words such as "haan kar do". Anything more, such as "yes, but at 5", goes to the AI, which prepares the plan again.
- Show every fact of a step. The browser never works one out.
- Only the newest plan can get a yes.
- The conversation stays in the browser's tab, and goes with it, with **New conversation** or by signing out.
- A page that doesn't look for changes by itself calls `useAfterAssistant(reload)`.
- After a change, send the `OWNER_CHANGED` event. Home and the menu then look again.
- Danger comes first, with the main button.
