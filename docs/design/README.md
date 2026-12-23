# Screens of the First design

Each screen has a picture (`.png`) and its source (`.html`). Look at the picture first, then copy exact sizes, colours and words from the source.

The source files are not web pages you can open. They use design-tool tags such as `<sc-if>`, `<sc-for>` and `{{ name }}`. Rebuild them as React components, and use the colour names in `frontend/src/app/globals.css`.

| File | Page |
|---|---|
| `chat-1-choose-time`, `chat-2-summary`, `chat-3-confirmed` | `/` |
| `chat-4-change-time`, `chat-5-cancel` | `/` |
| `backup-form` | `/form` |
| `login` | `/login` |
| `owner-today` | `/owner` |
| `owner-requests`, `owner-request-edit` | `/owner/requests` |
| `owner-chats` | `/owner/chats` |
| `owner-catalogue`, `owner-service-form`, `owner-product-form` | `/owner/catalogue` |
| `owner-schedule`, `owner-technician-form`, `owner-time-form`, `owner-answer-form` | `/owner/schedule` |

Names, prices, dates and phone numbers are samples. Real ones come from the API.
