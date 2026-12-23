# LLM: the connection to the AI provider

One interface with two versions, so the whole project runs without a key.

| File | Holds |
|---|---|
| `base.py` | `LLM.reply(system, messages, tools)`, which returns an `LLMReply`. Read its message format first |
| `mock.py` | A pretend AI. It searches the catalogue and says what it found |
| `live.py` | The real provider. **Not connected yet (SET-03)** |
| `__init__.py` | `get_llm()`, which picks one using `AI_MODE` |

## Contract

`reply` returns one of these:

- `LLMReply(tool_calls=[ToolCall(id, name, arguments)])`: run these tools and call `reply` again
- `LLMReply(text="...")`: the message for the customer

## Rules

- Provider code stays in `live.py`. Nothing outside this folder imports a provider's package.
- `live.py` translates our message format to the provider's, and back.
- Set a timeout. Turn every provider error into `AIUnavailable`, which the API sends as `ai_unavailable`.
- Read the key from `settings.llm_api_key`. Never log it or send it to the browser.
- Mock replies start with `[Mock AI]`, so nobody mistakes them for real ones.
- `arguments` is always a dictionary. Invalid JSON from the provider is an `AIUnavailable` error.
