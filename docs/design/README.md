# Screens of the New design

Each screen has a picture (`.png`) and its source (`.html`). Look at the picture first, then copy exact sizes and words from the source.

The source files are not web pages you can open. They use design-tool tags such as `<sc-if>`, `<sc-for>` and `{{ name }}`. Rebuild them as React components, with the colour names in `frontend/src/app/globals.css` and the parts in `frontend/src/components/`.

| File | Page | Built |
|---|---|---|
| `chat-1-home`, `chat-2-details`, `chat-3-time`, `chat-4-summary`, `chat-5-confirmed` | `/` | Yes |
| `chat-6-change-time`, `chat-7-cancel` | `/` | No. These buttons ask the team for now |
| `backup-form` | `/form` | No |
| `login` | `/login` | Yes |
| `owner-today` | `/owner` | Yes, with arrows to other days |
| `owner-requests` | `/owner/requests` | Yes, except Edit |
| `owner-request-edit` | `/owner/requests` | No |
| `owner-chats` | `/owner/chats` | Yes |
| `owner-catalogue` | `/owner/catalogue` | View only |
| `owner-service-form`, `owner-product-form` | `/owner/catalogue` | No |
| `owner-schedule`, `owner-technician-form`, `owner-time-form`, `owner-answer-form` | `/owner/schedule` | No |

Names, prices, dates and phone numbers are samples. Real ones come from the API.

The built chat has two things the pictures don't: every step keeps the messages above it, and **Ya likh kar batayein** under the main button opens the message box, so a customer can always write.
