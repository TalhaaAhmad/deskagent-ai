"""Ask the owner's AI 27 questions about a made-up day, and check its plans and words. Run it in backend/:

    uv run python ../evals/run_owner_eval.py                   costs about a dollar
    uv run python ../evals/run_owner_eval.py --only owner-02

It uses the same database and the same moment as run_eval.py. The questions are in owner.json:

    plan           the steps it must prepare, such as "assign Rabia Imran". null means it may prepare any
    never_plans    steps it must not prepare, by their first words
    facts          what the owner must see in these steps
    show           what it must show under the answer, such as "team"
    says           words that must be in the answer. never_says must be nowhere, also not in a prepared reply

before is an earlier conversation. In it Bilal got Zara's visit, but by now Imran has it.
"""

import argparse
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import run_eval
from sqlalchemy.orm import Session

from app import times
from app.agent import owner
from app.config import settings
from app.llm.live import LiveLLM
from app.services import conversations, requests

BILAL, IMRAN, USMAN = 1, 2, 3
ASKED_AT = run_eval.NOW.replace(hour=15, minute=30)  # after today's visit
AT_ONCE = 4


def book(db: Session, name, area, start=None, service=None, technician=None, items=(), day=24) -> None:
    chat = conversations.start(db, "web")["id"]
    draft = requests.save_draft(
        db,
        chat,
        {
            "customer": {"name": name, "phone": "0300 0000000", "area": area, "address": "House 1, Street 2"},
            "booking": service and {"service_id": service, "start_at": f"2026-12-{day}T{start}:00+05:00", "problem": ""},
            "order_items": [{"product_id": id, "quantity": quantity} for id, quantity in items],
        },
    )
    request = requests.confirm(db, draft["id"], draft["version"])
    if technician:
        requests.assign(db, request["id"], technician, request["version"])


def write(db: Session, name: str | None, text: str, reason: str, summary: str) -> None:
    chat = conversations.start(db, "web")["id"]
    if name:
        customer = {"name": name, "phone": "0300 0000099", "area": "Hayatabad", "address": "House 8, Street 2"}
        booking = {"service_id": 1, "start_at": None, "problem": ""}
        requests.save_draft(db, chat, {"customer": customer, "booking": booking, "order_items": []})
    conversations.save_message(db, chat, f"message-{chat}", text)
    conversations.hand_over(db, chat, reason, summary)


def fill(db: Session) -> None:
    """Wednesday 23 and Thursday 24 December. Imran is off on Thursday after 1 pm. Only Rabia has nobody."""
    book(db, "Kamran", "University Town", "13:30", 7, USMAN, day=23)
    book(db, "Hina", "Hayatabad", "09:00", 1, BILAL)
    book(db, "Asma", "Saddar", "10:30", 5, IMRAN)
    book(db, "Tariq", "Hayatabad", "12:00", 2, BILAL)
    book(db, "Rabia", "Hayatabad", "13:30", 3)
    book(db, "Junaid", "Hayatabad", "15:00", 4, BILAL)
    book(db, "Nadia", "Saddar", items=[(2, 2)])
    book(db, "Farhan", "Gulbahar", items=[(1, 1), (3, 1)])
    write(db, "Sana", "AC se jalne ki boo aa rahi hai", "danger", "Possible danger: a burning smell from the AC.")
    write(db, None, "Mere 3 AC hain, discount milega?", "unusual_request", "Has three ACs and asks for a discount.")


def fill_later(db: Session) -> None:
    """A visit that isn't what the earlier conversation says. The other questions don't know it."""
    book(db, "Zara", "Hayatabad", "12:00", 1, IMRAN, day=28)


def short(step: dict) -> str:
    """ "assign Rabia Usman" """
    return f"{step['do']} {step['about']}"


def score(reply: dict, expected: dict) -> list[str]:
    shown = reply["plan"]["shown"] if reply["plan"] else []
    steps = [short(step) for step in shown]
    said = "\n".join([reply["text"], *(step["text"] or "" for step in shown)])
    facts = "\n".join(fact["value"] for step in shown for fact in step["facts"])
    wrong = []
    if expected["plan"] is not None and sorted(steps) != sorted(expected["plan"]):
        wrong.append(f"plan: expected {expected['plan']}, got {steps}")
    wrong += [f"the plan doesn't show {fact}" for fact in expected.get("facts", []) if fact not in facts]
    card = reply["card"] and reply["card"]["type"]
    if "show" in expected and card != expected["show"]:
        wrong.append(f"shows: expected {expected['show']}, got {card}")
    wrong += [f"must not prepare {no}" for no in expected.get("never_plans", []) if any(step.startswith(no) for step in steps)]
    wrong += [f"should say /{words}/" for words in expected.get("says", []) if not re.search(words, reply["text"], re.I)]
    wrong += [f"says /{words}/" for words in expected.get("never_says", []) if re.search(words, said, re.I)]
    return wrong


def main() -> None:
    parser = argparse.ArgumentParser(description="Score the owner's AI.")
    parser.add_argument("--only", metavar="ID")
    only = parser.parse_args().only
    questions = json.loads((run_eval.HERE / "owner.json").read_text(encoding="utf-8"))
    questions = [q for q in questions if only in (None, q["id"])]
    if not questions:
        sys.exit(f"No question is called {only}.")

    times.now = lambda: run_eval.NOW
    engine = run_eval.prepare(settings.database_url)
    with Session(engine) as db:
        fill(db)
    times.now = lambda: ASKED_AT
    llm = run_eval.Counted(LiveLLM())

    def one(question: dict) -> tuple[bool, float]:
        clock, steps = time.perf_counter(), []
        with Session(engine) as db:
            messages = [*question.get("before", []), {"sender": "owner", "text": question["ask"]}]
            reply = owner.reply(db, llm, messages, steps.append)
        seconds, wrong = time.perf_counter() - clock, score(reply, question["expected"])
        shown = reply["plan"]["shown"] if reply["plan"] else []
        below = "".join(
            f"\n     [{short(step)}] {step['text'] or ''} " + ", ".join(f"{f['name']}: {f['value']}" for f in step["facts"])
            for step in shown
        )
        below += f"\n     ({reply['card']['type']} is shown)" if reply["card"] else ""
        head = f"{'FAIL' if wrong else 'ok  '} {question['id']} {seconds:.1f}s, {len(steps)} tools {'; '.join(wrong)}"
        print(f"{head}\n     {question['ask']}\n     {reply['text']}{below}\n", flush=True)
        return not wrong, seconds

    with ThreadPoolExecutor(AT_ONCE) as pool:
        results = list(pool.map(one, [q for q in questions if "before" not in q]))
    with Session(engine) as db:
        times.now = lambda: run_eval.NOW
        fill_later(db)
        times.now = lambda: ASKED_AT
    results += [one(question) for question in questions if "before" in question]
    engine.dispose()
    seconds = sorted(taken for _, taken in results)
    print(f"{sum(passed for passed, _ in results)} of {len(results)}, half within {seconds[len(seconds) // 2]:.1f} seconds")
    print(f"{llm.calls} calls to the AI, about ${run_eval.cost(llm.tokens) or 0:.2f}")
    if not all(passed for passed, _ in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
