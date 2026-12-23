"""Endpoints the owner's dashboard uses. See docs/API.md, sections 5 to 8.

There is no login yet, so run this on your own computer only.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.connection import get_db
from app.schemas import ProductList, ServiceList
from app.services import catalogue

router = APIRouter(prefix="/api/owner", tags=["owner"])

Db = Annotated[Session, Depends(get_db)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.get("/services")
def list_services(db: Db, limit: Limit = 50, offset: Offset = 0) -> ServiceList:
    return catalogue.list_services(db, limit, offset)


@router.get("/products")
def list_products(db: Db, limit: Limit = 50, offset: Offset = 0) -> ProductList:
    return catalogue.list_products(db, limit, offset)
