"""Start with: uv run uvicorn app.main:app --reload --port 8000 --timeout-keep-alive 75"""

from fastapi import FastAPI

from app.errors import add_error_handlers
from app.routes import auth, customer, owner, owner_setup


app = FastAPI(title="DeskAgent")
add_error_handlers(app)
app.include_router(customer.router)
app.include_router(auth.router)
app.include_router(owner.router)
app.include_router(owner_setup.router)
