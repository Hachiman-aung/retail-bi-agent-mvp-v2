from __future__ import annotations

import os
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker


class Base(DeclarativeBase):
    pass


class Branch(Base):
    __tablename__ = "branches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    sales: Mapped[list[Sale]] = relationship(back_populates="branch")
    inventory: Mapped[list[Inventory]] = relationship(back_populates="branch")


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sku: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    sales: Mapped[list[Sale]] = relationship(back_populates="product")
    inventory: Mapped[list[Inventory]] = relationship(back_populates="product")


class Sale(Base):
    __tablename__ = "sales"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    sold_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False, index=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    branch: Mapped[Branch] = relationship(back_populates="sales")
    product: Mapped[Product] = relationship(back_populates="sales")


class Inventory(Base):
    __tablename__ = "inventory"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False, index=True)
    stock_on_hand: Mapped[int] = mapped_column(Integer, nullable=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False)
    safety_stock_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    branch: Mapped[Branch] = relationship(back_populates="inventory")
    product: Mapped[Product] = relationship(back_populates="inventory")


def database_url() -> str:
    """Single connection seam for the application.

    Change this function, or set RETAIL_DATABASE_URL/DATABASE_URL, when moving
    between SQLite, PostgreSQL, or another SQLAlchemy-compatible provider.
    Models, analytics, and routes do not need to change.
    """
    target = os.getenv("RETAIL_DATABASE_URL") or os.getenv("DATABASE_URL") or "sqlite:///./retail.db"
    if target.startswith("postgres://"):
        return "postgresql+psycopg://" + target.removeprefix("postgres://")
    if target.startswith("postgresql://"):
        return "postgresql+psycopg://" + target.removeprefix("postgresql://")
    return target


def make_engine(url: str | None = None):
    target = url or database_url()
    connect_args = {"check_same_thread": False} if target.startswith("sqlite") else {}
    engine_options = {"connect_args": connect_args, "pool_pre_ping": True}
    if not target.startswith("sqlite"):
        engine_options.update(
            pool_size=int(os.getenv("DB_POOL_SIZE", "5")),
            max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "10")),
        )
    return create_engine(target, **engine_options)


engine = make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db(bind_engine=None) -> None:
    Base.metadata.create_all(bind=bind_engine or engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
