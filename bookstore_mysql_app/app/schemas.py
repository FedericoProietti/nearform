
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from .models import BookStatus


class BookBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=150)
    author: str = Field(..., min_length=1, max_length=100)
    isbn: str = Field(..., min_length=10, max_length=17)
    genre: str = Field(..., min_length=1, max_length=50)
    price: Decimal = Field(..., gt=0, decimal_places=2)
    stock: int = Field(..., ge=0)


class BookCreate(BookBase):
    pass


class BookUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=150)
    author: str | None = Field(default=None, min_length=1, max_length=100)
    isbn: str | None = Field(default=None, min_length=10, max_length=17)
    genre: str | None = Field(default=None, min_length=1, max_length=50)
    price: Decimal | None = Field(default=None, gt=0, decimal_places=2)
    stock: int | None = Field(default=None, ge=0)
    status: BookStatus | None = None


class StockAdjustment(BaseModel):
    quantity: int = Field(..., gt=0)


class BookRead(BookBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: BookStatus
