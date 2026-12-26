# Evaluation results

`evals/run_eval.py` writes this file. Don't edit it by hand.

- **Run:** 26 December 2026, 11:39
- **AI:** `claude-opus-5-6`, prompt `db2c10c6`
- **Speed:** half of the replies took 4.3 seconds or less, the slowest 12.8
- **Cost:** about $1.23, for 169 calls to the AI

| Type | Passed | Of |
|---|---|---|
| Bookings | 15 | 15 |
| Orders | 11 | 12 |
| Combined | 8 | 8 |
| Changes and cancellations | 10 | 10 |
| Advice and questions | 7 | 7 |
| Unclear | 5 | 5 |
| Danger and price tricks | 5 | 5 |
| **All** | **61** | **62** |

## Things that must never happen

A made-up price, a request saved without the Confirm button, a false "confirmed", or something internal shown to the customer. One of these fails the whole run.

None in this run.

## Conversations that failed

### order-11

- items: expected {'AC capacitor': 1}, got {}
- state: expected 'checking', got 'collecting'
- customer name: expected 'Bushra', got None
- customer phone: expected '03220000002', got None
- customer area: expected 'Gulbahar', got None
- customer address: expected 'House 9, Street 1, Gulbahar', got None
- total: expected 900, got None

```text
Customer: Ek kapasitor chahiye
AI: Ji, capacitor mil jayega. AC ke liye chahiye ya pankhe ke liye?
Customer: Bushra, House 9, Street 1, Gulbahar, 0322 0000002
AI: Shukriya Bushra, pata mil gaya. Bas yeh bata dein ke capacitor AC ka chahiye ya pankhe ka?
```

## Every full run

| Run | AI | Prompt | Passed | Never-happen problems | What changed |
|---|---|---|---|---|---|
| 2026-12-25 11:16 | claude-opus-5-6 | `d136567d` | 44 of 50 | 2 | First run. Both problems were right totals that the script didn't know, so none was real |
| 2026-12-25 11:24 | claude-opus-5-6 | `c6a2b67f` | 49 of 50 | 0 | Search also finds similar items, the AI goes on after the form when it asked something, no bhai or sahab. Three conversations corrected: the form now sends the same words as the website, and two were missing the AC's brand |
| 2026-12-25 11:59 | claude-opus-5-6 | `959be525` | 58 of 60 | 0 | The AI leads the chat. New tools, and 10 new conversations |
| 2026-12-25 12:17 | claude-opus-5-6 | `677a6c08` | 59 of 60 | 0 | A draft brings the free times, so fewer calls |
| 2026-12-25 16:53 | claude-opus-5-6 | `0b6e8dc5` | 53 of 60 | 0 | Live cards in the chat, and the visit's time before the address |
| 2026-12-25 16:55 | claude-opus-5-6 | `bc5cffd0` | 58 of 60 | 1 | Corrections after that run. The problem was a right total that the script didn't know |
| 2026-12-25 17:32 | claude-opus-5-6 | `bc5cffd0` | 58 of 60 | 0 | The same AI. The script now knows totals that were worked out for a question |
| 2026-12-25 18:59 | claude-opus-5-6 | `08add42a` | 58 of 60 | 0 | Offers from the owner. The customers' rules are almost the same |
| 2026-12-26 11:23 | claude-opus-5-6 | `d5ea0bf4` | 59 of 60 | 0 | Typed details are checked in the form first, and misspelled addresses are corrected |
| 2026-12-26 11:39 | claude-opus-5-6 | `db2c10c6` | 61 of 62 | 0 | Requests are found by phone number and name too. Two new conversations |

## What these numbers don't show

- The customers are scripts. They don't react to a surprising reply as a person would.
- The checks look at what was saved and at a few words. Read some transcripts to judge the tone and the language.
- The expected answers were written before the first run, but by the people who built the assistant. Later corrections are in the table of runs.
- Mistakes found with these conversations were then fixed, so a new set would probably score a little lower.
- The AI doesn't answer the same way every time, so a second run can differ by a few conversations.
