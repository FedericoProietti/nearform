from fastapi import HTTPException, status
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy.orm import Session

from . import cache, crud
from .events import EventPublisher
from .models import Book, BookStatus
from .schemas import BookCreate, BookRead, BookUpdate


def _book_payload(book: Book) -> dict:
    return BookRead.model_validate(book).model_dump(mode="json")


def _ensure_unique_isbn(
    db: Session,
    isbn: str,
    current_book_id: int | None = None,
) -> None:
    book = crud.get_book_by_isbn(db, isbn)
    if book and book.id != current_book_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Book with ISBN {isbn} already exists.",
        )


def get_book_or_404(db: Session, book_id: int) -> Book:
    book = crud.get_book(db, book_id)
    if book is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Book with id {book_id} was not found.",
        )
    return book


def create_book(
    db: Session,
    redis_client: Redis,
    events: EventPublisher,
    payload: BookCreate,
) -> Book:
    _ensure_unique_isbn(db, payload.isbn)
    book = crud.create_book(db, payload)

    try:
        cache.invalidate_book_lists(redis_client)
    except RedisError:
        pass

    events.publish("book.created", _book_payload(book))
    return book


def list_books(
    db: Session,
    redis_client: Redis,
    search: str | None = None,
    genre: str | None = None,
    status_filter: BookStatus | None = None,
) -> list[dict] | list[Book]:
    key = cache.list_cache_key(
        search=search,
        genre=genre,
        status=status_filter.value if status_filter else None,
    )

    try:
        cache.track_search(redis_client, search)
        cached = cache.get_json(redis_client, key)
        if cached is not None:
            return cached
    except RedisError:
        cached = None

    books = crud.list_books(db, search=search, genre=genre, status=status_filter)

    try:
        cache.set_json(redis_client, key, [_book_payload(book) for book in books])
    except RedisError:
        pass

    return books


def get_book(db: Session, redis_client: Redis, book_id: int) -> dict | Book:
    key = cache.book_cache_key(book_id)

    try:
        cached = cache.get_json(redis_client, key)
        if cached is not None:
            return cached
    except RedisError:
        pass

    book = get_book_or_404(db, book_id)

    try:
        cache.set_json(redis_client, key, _book_payload(book))
    except RedisError:
        pass

    return book


def replace_book(
    db: Session,
    redis_client: Redis,
    events: EventPublisher,
    book_id: int,
    payload: BookCreate,
) -> Book:
    book = get_book_or_404(db, book_id)
    _ensure_unique_isbn(db, payload.isbn, current_book_id=book_id)
    updated = crud.replace_book(db, book, payload)

    try:
        cache.invalidate_book(redis_client, book_id)
    except RedisError:
        pass

    events.publish("book.updated", _book_payload(updated))
    return updated


def update_book(
    db: Session,
    redis_client: Redis,
    events: EventPublisher,
    book_id: int,
    payload: BookUpdate,
) -> Book:
    book = get_book_or_404(db, book_id)
    if payload.isbn is not None:
        _ensure_unique_isbn(db, payload.isbn, current_book_id=book_id)

    updated = crud.update_book(db, book, payload)

    try:
        cache.invalidate_book(redis_client, book_id)
    except RedisError:
        pass

    events.publish("book.updated", _book_payload(updated))
    return updated


def restock_book(
    db: Session,
    redis_client: Redis,
    events: EventPublisher,
    book_id: int,
    quantity: int,
) -> Book:
    book = get_book_or_404(db, book_id)
    previous_stock = book.stock
    book.stock += quantity
    book.status = crud.calculate_status(book.stock, book.status)
    db.commit()
    db.refresh(book)

    try:
        cache.invalidate_book(redis_client, book_id)
    except RedisError:
        pass

    events.publish(
        "book.restocked",
        {
            **_book_payload(book),
            "quantity": quantity,
            "previous_stock": previous_stock,
        },
    )
    return book


def sell_book(
    db: Session,
    redis_client: Redis,
    events: EventPublisher,
    book_id: int,
    quantity: int,
) -> Book:
    book = get_book_or_404(db, book_id)

    if book.status == BookStatus.DISCONTINUED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot sell a discontinued book.",
        )

    if quantity > book.stock:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Not enough stock available.",
        )

    previous_stock = book.stock
    book.stock -= quantity
    book.status = crud.calculate_status(book.stock, book.status)
    db.commit()
    db.refresh(book)

    try:
        cache.invalidate_book(redis_client, book_id)
    except RedisError:
        pass

    events.publish(
        "book.sold",
        {
            **_book_payload(book),
            "quantity": quantity,
            "previous_stock": previous_stock,
        },
    )

    if book.status == BookStatus.OUT_OF_STOCK:
        events.publish("book.out_of_stock", _book_payload(book))

    return book


def delete_book(
    db: Session,
    redis_client: Redis,
    events: EventPublisher,
    book_id: int,
) -> None:
    book = get_book_or_404(db, book_id)
    payload = _book_payload(book)
    crud.delete_book(db, book)

    try:
        cache.invalidate_book(redis_client, book_id)
    except RedisError:
        pass

    events.publish("book.deleted", payload)


def get_top_searches(redis_client: Redis, limit: int = 10) -> list[dict[str, int | str]]:
    try:
        return cache.top_searches(redis_client, limit=limit)
    except RedisError:
        return []
