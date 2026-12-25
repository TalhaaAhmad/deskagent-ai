"""Product stock. Call take and put_back inside transaction(db, lock=True)."""

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import Product
from app.errors import ApiError


def _short(name: str, left: int) -> ApiError:
    words = f"{name} sirf {left} baqi hai." if left else f"{name} is waqt stock mein nahi hai."
    return ApiError("out_of_stock", words)


def check(db: Session, product_id: int, quantity: int) -> dict:
    product = db.get(Product, product_id)
    if product is None or not product.active:
        raise ApiError("invalid_input", "Ye product nahi mila.", {"product_id": "Choose a product from the list."})
    return {"available": product.stock >= quantity, "stock": product.stock}


def require(product: Product, quantity: int) -> None:
    if product.stock < quantity:
        raise _short(product.name, product.stock)


def take(db: Session, items: dict[int, int]) -> None:
    """items is {product_id: quantity}. Raises out_of_stock, and the caller's transaction undoes the rest."""
    for product_id, quantity in items.items():
        enough = (Product.id == product_id, Product.stock >= quantity)
        if db.execute(update(Product).where(*enough).values(stock=Product.stock - quantity)).rowcount == 0:
            raise _short(*db.execute(select(Product.name, Product.stock).where(Product.id == product_id)).one())


def put_back(db: Session, items: dict[int, int]) -> None:
    for product_id, quantity in items.items():
        db.execute(update(Product).where(Product.id == product_id).values(stock=Product.stock + quantity))
