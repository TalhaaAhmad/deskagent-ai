# The Premium design

The pictures (`.png`) show each screen, and the sources (`.html`) hold the exact sizes, colours and words. Look at the picture first.

The sources are not web pages you can open. They use design-tool tags such as `<sc-if>`, `<sc-for>` and `{{ name }}`. Rebuild them as React components, with the colour names in `frontend/src/app/globals.css` and the parts in `frontend/src/components/`.

| Source | Page | Pictures |
|---|---|---|
| `chat.html`: every live part of the chat, and when it appears | `/`, `/form` | `chat-*-computer`, `phone-*` |
| `login.html` | `/login` | `login` |
| `owner-home.html`, `owner-home-phone.html`: with the answers of the owner's AI | `/owner` | `owner-home*`, `phone-confirm-home-reply` |
| `owner-requests.html` | `/owner/requests` | `owner-requests` |
| `owner-chats.html` | `/owner/chats` | `owner-chats`, `phone-confirm-home-reply` |
| `owner-catalogue.html`: services, products and answers | `/owner/catalogue` | `owner-catalogue*` |
| `owner-schedule.html` | `/owner/schedule` | `owner-schedule` |

Names, prices, dates and phone numbers are samples. Real ones come from the API. "Aangan" stands for the business name: it is set in one place, `frontend/src/lib/brand.js`.
