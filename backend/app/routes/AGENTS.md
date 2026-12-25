# Routes: the API endpoints

Owner: Talha. Isam owns the services these routes call.

Each function here checks its input, calls one service and returns the result. The full contract, with JSON examples, is `docs/API.md`.

## Files

| File | Endpoints | Contract |
|---|---|---|
| `customer.py` | The chat and the backup form | Section 4 |
| `owner.py` | Today, requests, chats and the assistant | Sections 5 and 8 |
| `owner_setup.py` | The catalogue, the schedule and the answers | Sections 6 and 7 |
| `auth.py` | Sign in and out | Section 7 |
| `live.py` | No endpoint: sends an AI's answer line by line | |

## Customer endpoints

All need the `X-Chat-Token` header, except health, starting a chat, the catalogue and slots. A wrong token gets `not_found`.

| Endpoint | Body | Returns | Built |
|---|---|---|---|
| GET `/api/health` | | `status`, `ai_mode` | Yes |
| POST `/api/conversations` | `channel` | `id`, `token`, `state`, `messages` | Yes |
| GET `/api/conversations/{id}?after=` | | The chat, with `draft` or `request` | Yes |
| POST `/api/conversations/{id}/messages` | `client_message_id`, `text`, `action` | `ChatReply` | Yes |
| POST `/api/conversations/{id}/handover` | | `message`, `state` | Yes |
| POST `/api/drafts/{id}/confirm` | `version` | `message`, `state`, `request` | Yes |
| POST `/api/conversations/{id}/messages/live` | The same | Lines: `step`, then `reply` or `error` | Yes |
| POST `/api/changes/{id}/confirm` | | Same as draft confirm | Yes |
| GET `/api/catalogue` | | `services`, `products`, `areas` | Yes |
| GET `/api/slots?service_id=&area=&date=` | | `days` | Yes |
| POST `/api/conversations/{id}/drafts` | `customer`, `booking`, `order_items` | `Draft` | Yes |

## Owner endpoints

Every one needs the `session` cookie. The routers in `owner.py` and `owner_setup.py` ask for it, so a new endpoint there is protected by itself. A test checks all of them.

| Screen | Endpoints under `/api/owner` | Built |
|---|---|---|
| Today | GET `/today` | Yes |
| Assistant | POST `/assistant/live` | Yes |
| Requests | GET `/requests`, GET `/requests/{id}`, GET `/requests/{id}/technicians`, PUT `/requests/{id}/technician`, POST `/requests/{id}/status`, POST `/requests/{id}/pack` | Yes |
| Requests | PATCH `/requests/{id}` | Yes |
| Catalogue | GET `/services`, GET `/products` | Yes |
| Catalogue | POST and PATCH for `/services` and `/products` | Yes |
| Schedule | `/technicians`, `/availability`, `/faqs` | Yes |
| Chats | `/conversations`, with `/take-over`, `/give-back`, `/messages` | Yes |

Mark an endpoint "Yes" here when it is built and tested.

## Working with the services

The function names, inputs and errors are in `../services/AGENTS.md`. Agree a service's name and inputs with Isam before writing its route. If a route needs a new rule, ask Isam to add it to the service, rather than writing it here.

## Rules

- `POST` that creates something returns `201`. `DELETE` and logout return `204`. Everything else returns `200`.
- Lists take `limit` (default 50, maximum 100) and `offset`, and return `items` and `total`.
- Give each route a return type from `app/schemas.py`, so a wrong shape fails in tests.
- Raise `ApiError` for every expected problem. Never return an error dictionary yourself.
- After `draft_changed`, `slot_taken` and the other confirm errors, send the new `state`, `days` and `draft` in `extra`.

## Example

```python
@router.get("/services")
def list_services(db: Db, limit: Limit = 50, offset: Offset = 0) -> ServiceList:
    return catalogue.list_services(db, limit, offset)
```
