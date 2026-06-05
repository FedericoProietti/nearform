from typing import cast

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .models import Book, BookStatus
from .schemas import BookCreate, BookUpdate


def calculate_status(stock: int, current_status: BookStatus | None = None) -> BookStatus:
    """Return the correct book status from stock, preserving discontinued books."""
    if current_status == BookStatus.DISCONTINUED:
        return BookStatus.DISCONTINUED
    return BookStatus.AVAILABLE if stock > 0 else BookStatus.OUT_OF_STOCK


def get_book(db: Session, book_id: int) -> Book | None:
    """Fetch one book by primary key, or return None when it does not exist."""
    return cast(Book | None, db.get(Book, book_id))


def get_book_by_isbn(db: Session, isbn: str) -> Book | None:
    """Fetch one book by ISBN, or return None when no matching book exists."""
    return db.scalar(select(Book).where(Book.isbn == isbn))


def list_books(
    db: Session,
    search: str | None = None,
    genre: str | None = None,
    status: BookStatus | None = None,
) -> list[Book]:
    """Return books ordered by id, optionally filtered by search text, genre, or status."""
    statement = select(Book)

    if search:
        value = f"%{search}%"
        statement = statement.where(
            or_(
                Book.__table__.c.title.ilike(value),
                Book.__table__.c.author.ilike(value),
                Book.__table__.c.isbn.ilike(value),
                Book.__table__.c.genre.ilike(value),
            )
        )

    if genre:
        statement = statement.where(Book.genre == genre)

    if status:
        statement = statement.where(Book.status == status)

    return list(db.scalars(statement.order_by(Book.id)))


def create_book(db: Session, payload: BookCreate) -> Book:
    """Create and persist a book, deriving its initial status from stock."""
    book = Book(
        **payload.model_dump(),
        status=calculate_status(payload.stock),
    )
    db.add(book)
    db.commit()
    db.refresh(book)
    return book


def replace_book(db: Session, book: Book, payload: BookCreate) -> Book:
    """Replace all editable book fields and recalculate status from the new stock."""
    for field, value in payload.model_dump().items():
        setattr(book, field, value)
    book.status = calculate_status(payload.stock, book.status)
    db.commit()
    db.refresh(book)
    return book


def update_book(db: Session, book: Book, payload: BookUpdate) -> Book:
    """Apply a partial book update and recalculate status unless it is explicitly provided."""
    updates = payload.model_dump(exclude_unset=True)

    for field, value in updates.items():
        setattr(book, field, value)

    if "status" not in updates:
        book.status = calculate_status(book.stock, book.status)

    db.commit()
    db.refresh(book)
    return book


def delete_book(db: Session, book: Book) -> None:
    """Delete a book from the database and commit the transaction."""
    db.delete(book)
    db.commit()
