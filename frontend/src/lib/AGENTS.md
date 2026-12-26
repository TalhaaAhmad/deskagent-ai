# Lib: talking to the server, and showing values

| File | Holds |
|---|---|
| `api.js` | One function for every endpoint in `docs/API.md`, in three groups: `customer`, `auth`, `owner` |
| `format.js` | `rupees`, `time`, `day`, `phone`, `hours` |

All the functions in `api.js` are written, even where the backend isn't. An endpoint that isn't built answers `not_found`.

`voice.js` records and plays voice messages: `useMicrophone()` says whether to show a microphone, `useRecorder()` records, `useSound()` brings the sound of a message, and `playOrPause()` is the one player of the page. `voiceWords.js` holds the words of the buttons, and `recording.js` the parts that need no browser.

## Using `api.js`

```js
import { ApiError, owner } from "@/lib/api";

try {
  const saved = await owner.assign(17, 1, 3);
} catch (error) {
  // error.code     "technician_busy": decide what to do
  // error.message  safe to show
  // error.fields   { phone: "Enter 11 digits, starting with 03." }
  // error.data     the whole response, with state, days and draft after a failed confirm
}
```

| `error.code` | Meaning |
|---|---|
| `not_signed_in` | Go to `/login` |
| `invalid_input` | Show `fields` beside the inputs |
| `not_found` | It doesn't exist, or the endpoint isn't built yet |
| `server_error` | Unexpected, or no connection |

The full list of codes is in `docs/API.md`, section 2.

## Rules

- Names stay as the API sends them, such as `start_at`. Don't rename them to `startAt`.
- Change `docs/API.md` before changing a path or a body here.
- Test `format.js` with `pnpm test`.
