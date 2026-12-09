from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from decimal import Decimal
from database import get_db
from models import CartItem, Customer, Product
from schemas import CartAdd, CartItemOut, CartLine, CartQuantityUpdate, CartView

router = APIRouter(prefix="/cart", tags=["cart"])

MAX_QTY = 99


def require_customer(db: Session, customer_id: int) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer


def require_item(db: Session, customer_id: int, product_id: int) -> CartItem:
    require_customer(db, customer_id)
    item = db.get(CartItem, (customer_id, product_id))
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found in this customer's cart")
    return item


def save(db: Session):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="The cart changed at the same time or a referenced record was removed. Please retry.",
        )


@router.post("", response_model=CartItemOut, status_code=201)
def add_to_cart(data: CartAdd, response: Response, db: Session = Depends(get_db)):
    require_customer(db, data.customer_id)
    if db.get(Product, data.product_id) is None:
        raise HTTPException(status_code=404, detail="Product not found")

    item = db.get(CartItem, (data.customer_id, data.product_id))
    if item is None:
        item = CartItem(
            customer_id=data.customer_id,
            product_id=data.product_id,
            quantity=data.quantity,
        )
        db.add(item)
    else:
        new_quantity = item.quantity + data.quantity
        if new_quantity > MAX_QTY:
            raise HTTPException(
                status_code=422,
                detail=f"Maximum {MAX_QTY} per product. The cart already has {item.quantity}.",
            )
        item.quantity = new_quantity
        response.status_code = 200  # updated, not newly created

    save(db)
    db.refresh(item)
    return item


@router.get("", response_model=list[CartItemOut])
def list_cart(
    customer_id: int | None = Query(default=None, gt=0),
    product_id: int | None = Query(default=None, gt=0),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    stmt = select(CartItem)
    if customer_id is not None:
        stmt = stmt.where(CartItem.customer_id == customer_id)
    if product_id is not None:
        stmt = stmt.where(CartItem.product_id == product_id)
    stmt = stmt.order_by(CartItem.customer_id, CartItem.product_id).offset(skip).limit(limit)
    return db.scalars(stmt).all()


@router.get("/{customer_id}", response_model=list[CartItemOut])
def get_customer_cart(customer_id: int, db: Session = Depends(get_db)):
    require_customer(db, customer_id)
    stmt = select(CartItem).where(CartItem.customer_id == customer_id).order_by(CartItem.product_id)
    return db.scalars(stmt).all()

@router.get("/{customer_id}/view", response_model=CartView)
def view_cart(customer_id: int, db: Session = Depends(get_db)):
    customer = require_customer(db, customer_id)

    stmt = (
        select(
            Product.product_id,
            Product.name,
            Product.price,
            Product.image_url,
            CartItem.quantity,
        )
        .join(CartItem, CartItem.product_id == Product.product_id)
        .where(CartItem.customer_id == customer_id)
        .order_by(Product.product_id)
    )
    rows = db.execute(stmt).all()

    items = []
    cart_total = Decimal("0")
    total_units = 0
    for row in rows:
        line_total = row.price * row.quantity
        cart_total += line_total
        total_units += row.quantity
        items.append(
            CartLine(
                product_id=row.product_id,
                product_name=row.name,
                price=row.price,
                image_url=row.image_url,
                quantity=row.quantity,
                line_total=line_total,
            )
        )

    return CartView(
        customer_id=customer.customer_id,
        customer_name=customer.name,
        items=items,
        item_count=total_units,
        cart_total=cart_total,
    )
@router.get("/{customer_id}/{product_id}", response_model=CartItemOut)
def get_cart_item(customer_id: int, product_id: int, db: Session = Depends(get_db)):
    return require_item(db, customer_id, product_id)


@router.put("/{customer_id}/{product_id}", response_model=CartItemOut)
def set_quantity(
    customer_id: int,
    product_id: int,
    data: CartQuantityUpdate,
    db: Session = Depends(get_db),
):
    item = require_item(db, customer_id, product_id)
    item.quantity = data.quantity
    save(db)
    db.refresh(item)
    return item


@router.delete("/{customer_id}/{product_id}", status_code=204)
def remove_item(customer_id: int, product_id: int, db: Session = Depends(get_db)):
    item = require_item(db, customer_id, product_id)
    db.delete(item)
    db.commit()


@router.delete("/{customer_id}", status_code=204)
def clear_cart(customer_id: int, db: Session = Depends(get_db)):
    require_customer(db, customer_id)
    for item in db.scalars(select(CartItem).where(CartItem.customer_id == customer_id)).all():
        db.delete(item)
    db.commit()