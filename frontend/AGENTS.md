# Frontend

Next.js with Tailwind CSS, in JavaScript. It runs at `http://127.0.0.1:3000` and forwards every `/api` call to the backend.

## Pages

| Address | Page | Folder | Built |
|---|---|---|---|
| `/` | Customer chat | `src/app/` | Yes |
| `/form` | The chat without the AI, with taps alone | `src/app/form/` | Yes |
| `/login` | Owner sign-in | `src/app/login/` | Yes |
| `/owner` | Home, with the owner's AI | `src/app/owner/` | Yes |
| `/owner/requests` | Requests | `src/app/owner/requests/` | Yes |
| `/owner/chats` | Chats | `src/app/owner/chats/` | Yes |
| `/owner/catalogue` | Catalogue | `src/app/owner/catalogue/` | Yes |
| `/owner/schedule` | Schedule | `src/app/owner/schedule/` | Yes |

Each folder has an `AGENTS.md` with what the page does and its API contract.

## Building a page

1. Read the folder's `AGENTS.md` and look at its picture in `docs/design/`.
2. Copy how `src/app/owner/catalogue/page.js` works.
3. Get data only through `src/lib/api.js`. Never call `fetch` in a page.
4. Show money and times with `src/lib/format.js`.
5. Use `src/components/ui/` for buttons, fields and icons, `src/components/owner/Split.js` for a list with details, and `EditForm.js` for a form that adds or edits something. `src/components/AGENTS.md` lists them.
6. If the backend endpoint isn't ready, use sample data in the exact shape of `docs/API.md`, and remove it afterwards.

## Every page must handle

- **Loading:** say what is loading.
- **Nothing to show:** say so in plain words.
- **An error:** show `error.message` and a way to try again. Show `error.fields` beside the matching inputs.
- **A phone, a tablet and a computer:** try 375, 768 and 1280 pixels. The page itself never scrolls sideways.
- **A slow request:** disable the button while it runs, so nothing is sent twice.

## Rules

- The browser never calculates a total, a free time or stock.
- Show customer text as plain text. Never use `dangerouslySetInnerHTML`.
- Use the colour names in `src/app/globals.css`, such as `bg-brand`. Don't write hex colours in a page.
- Every input has a label, and everything works with a keyboard.
- A page with a list and one open row keeps the row in the address, with `src/lib/useOpenId.js`. Link to it with `?id=`.
- Next.js keeps recent pages alive in the background. Load data in `useEffect` and stop timers in its cleanup, so a page refreshes when it is opened again.
- Don't upgrade Next.js or other packages before Sunday, even if a reminder suggests it.

<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

<!-- BEGIN:nextjs-agent-upgrade -->

## Next.js upgrade reminders

Upgrade reminders emitted by this project's installed Next.js CLI during `next dev` or `next build` are part of the `experimental.agentUpgrade` workflow. Follow these reminders' instructions while respecting user instructions declining upgrades.

<!-- END:nextjs-agent-upgrade -->
