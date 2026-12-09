from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models import Customer
from schemas import CustomerCreate, CustomerOut, CustomerPatch

router = APIRouter(prefix="/customers", tags=["customers"])


def email_taken(db: Session, email: str, exclude_id: int | None = None) -> bool:
    """True if another customer already uses this email."""
    stmt = select(Customer.customer_id).where(Customer.email == email)
    if exclude_id is not None:
        stmt = stmt.where(Customer.customer_id != exclude_id)
    return db.scalar(stmt) is not None


def save(db: Session):
    """Commit, turning a database duplicate error into a clean 409."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already registered")


@router.post("", response_model=CustomerOut, status_code=201)
def create_customer(data: CustomerCreate, db: Session = Depends(get_db)):
    if email_taken(db, data.email):
        raise HTTPException(status_code=409, detail="Email already registered")

    customer = Customer(**data.model_dump())
    db.add(customer)
    save(db)
    db.refresh(customer)
    return customer


@router.get("", response_model=list[CustomerOut])
def list_customers(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    stmt = select(Customer).order_by(Customer.customer_id).offset(skip).limit(limit)
    return db.scalars(stmt).all()


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(customer_id: int, db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer


@router.put("/{customer_id}", response_model=CustomerOut)
def replace_customer(customer_id: int, data: CustomerCreate, db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    if email_taken(db, data.email, exclude_id=customer_id):
        raise HTTPException(status_code=409, detail="Email already registered")

    for field, value in data.model_dump().items():
        setattr(customer, field, value)
    save(db)
    db.refresh(customer)
    return customer


@router.patch("/{customer_id}", response_model=CustomerOut)
def update_customer(customer_id: int, data: CustomerPatch, db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=400, detail="Send at least one field to update")
    if "email" in changes and email_taken(db, changes["email"], exclude_id=customer_id):
        raise HTTPException(status_code=409, detail="Email already registered")

    for field, value in changes.items():
        setattr(customer, field, value)
    save(db)
    db.refresh(customer)
    return customer


@router.delete("/{customer_id}", status_code=204)
def delete_customer(customer_id: int, db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    db.delete(customer)
    db.commit()