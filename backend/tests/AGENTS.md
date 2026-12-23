# Backend tests

Run `uv run pytest` in `backend/`. The tests use a separate database, `deskagent_test`, which `setup.sql` creates. Before each test it is emptied and gets the sample data for 23 December 2026.

| Fixture | Gives you |
|---|---|
| `client` | The API, for `client.get("/api/...")` |
| `db` | A session on the same database, to prepare data or check what was saved |
| `engine` | For tests that need several sessions at once |

- Test an endpoint with the exact JSON in `docs/API.md`, so a changed shape fails here first.
- Test the errors as well as the success.
- Test simultaneous bookings with threads, each with its own `Session(engine)`. Copy `test_only_one_of_two_customers_gets_the_last_item`.
- Tests never call the real AI. Use `MockLLM`, or a small fake like the one in `test_agent.py`.
- Use fixed dates, never today's date.
- Don't run two test runs at once, because they share the test database.
