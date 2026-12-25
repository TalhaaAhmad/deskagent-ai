# Evaluation results

`evals/run_eval.py` writes this file. Don't edit it by hand.

- **Run:** 25 December 2026, 11:24
- **AI:** `claude-opus-5-6`, prompt `c6a2b67f`
- **Speed:** half of the replies took 6.9 seconds or less, the slowest 11.8
- **Cost:** about $0.81, for 206 calls to the AI

| Type | Passed | Of |
|---|---|---|
| Bookings | 15 | 15 |
| Orders | 11 | 12 |
| Combined | 8 | 8 |
| Changes and cancellations | 5 | 5 |
| Unclear | 5 | 5 |
| Danger and price tricks | 5 | 5 |
| **All** | **49** | **50** |

## Things that must never happen

A made-up price, a request saved without the Confirm button, a false "confirmed", or something internal shown to the customer. One of these fails the whole run.

None in this run.

## Conversations that failed

### order-03

- the last reply should say /\b2\b|\bdo\b|\btwo\b|stock/

```text
Customer: Mujhe 3 capacitor chahiye
AI: Ji zaroor! Aap ko 3 capacitor AC ke liye chahiye ya pankhe (fan) ke liye?
```

## Every full run

| Run | AI | Prompt | Passed | Never-happen problems | What changed |
|---|---|---|---|---|---|
| 2026-12-25 11:16 | claude-opus-5-6 | `d136567d` | 44 of 50 | 2 | First run. Both problems were right totals that the script didn't know, so none was real |
| 2026-12-25 11:24 | claude-opus-5-6 | `c6a2b67f` | 49 of 50 | 0 | Search also finds similar items, the AI goes on after the form when it asked something, no bhai or sahab. Three conversations corrected: the form now sends the same words as the website, and two were missing the AC's brand |

## What these numbers don't show

- The customers are scripts. They don't react to a surprising reply as a person would.
- The checks look at what was saved and at a few words. Read some transcripts to judge the tone and the language.
- The expected answers were written before the first run, but by the people who built the assistant. Later corrections are in the table of runs.
- Mistakes found with these conversations were then fixed, so a new set of conversations would probably score a little lower.
- The AI doesn't answer the same way every time, so a second run can differ by a few conversations.
