"""A plan: steps the owner's AI prepared, which wait for the owner's yes.

First it is tried out: every step runs for real in one transaction, which is then undone. So the owner sees what will
really happen, and what is impossible never reaches them. After the yes, the same steps run again and stay, all of
them or none. If anything looks different by then, nothing is saved and the owner checks the new facts.
"""

from typing import Annotated

from pydantic import Field, TypeAdapter
from sqlalchemy.orm import Session

from app.agent.customer_steps import Book, GiveBack, Message, Offer
from app.agent.steps import (
    AddAnswer,
    AddProduct,
    AddService,
    AddTechnician,
    Assign,
    EditAnswer,
    EditProduct,
    EditRequest,
    EditService,
    EditTechnician,
    Finish,
    Move,
    SetHours,
)
from app.db.connection import together
from app.errors import ApiError
from app.services import reference

MOST_STEPS = 15

AnyStep = Annotated[
    Assign | Move | EditRequest | Finish | Message | Offer | Book | GiveBack
    | AddTechnician | EditTechnician | SetHours
    | AddService | EditService | AddProduct | EditProduct | AddAnswer | EditAnswer,
    Field(discriminator="do"),
]
Steps = Annotated[list[AnyStep], Field(min_length=1, max_length=MOST_STEPS)]
STEPS = TypeAdapter(Steps)


def _run(db: Session, steps: Steps) -> list[dict]:
    done = []
    for number, step in enumerate(steps, 1):
        try:
            done.append({"do": step.do, **step.run(db)})
        except ApiError as problem:
            where = f"Step {number}: " if len(steps) > 1 else ""
            raise ApiError(problem.code, f"{where}{problem.message}", problem.fields) from problem
    return done


def try_out(db: Session, steps: Steps) -> list[dict]:
    """What the owner has to check. Nothing stays saved. Raises what makes the plan impossible."""
    with together(db) as whole:
        would_do = _run(db, steps)
        whole.undo()
    return would_do


def carry_out(db: Session, steps: Steps, approved: list[dict]) -> dict:
    """approved is what the owner saw. If the steps would now do something else, they are only shown again."""
    with together(db) as whole:
        did = _run(db, steps)
        if did != approved:
            whole.undo()
    reference.forget()  # only now is it saved, so nobody can have read the old catalogue in between
    return {"done": did == approved, "shown": did}
