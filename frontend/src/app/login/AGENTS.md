# Sign in: `/login`

Lets the owner and staff into the dashboard.

- **Design:** `login` in `docs/design/`
- **Contract:** `docs/API.md`, section 7

## API

| When | Function | Send | Get back |
|---|---|---|---|
| Sign in | `auth.login(email, password)` | `email`, `password` | `id`, `name`, `email`, `role` |

The server sets a `session` cookie. JavaScript can't read it, and the browser sends it by itself. Never keep the password or a token in the browser.

## What the page does

1. After a successful sign-in, go to the page in `?next=`, but only if it is under `/owner`. Otherwise go to Today.
2. For `wrong_login`, show the message above the button and keep the email.
3. For `too_many_requests`, show the message. It is five tries in 15 minutes.

## Rules

- Never say whether an email exists.
- There is no "Forgot password" and no sign-up in this version.
- Use `type="email"`, `type="password"` and the right `autoComplete` values, so password managers work.

## Done when

- [x] Enter submits the form
- [x] A signed-out visitor to any `/owner` page lands here
