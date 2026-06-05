from contextlib import asynccontextmanager
from pathlib import Path
import sys
from typing import Annotated

from fastapi import Depends, FastAPI, Query, status
from redis import Redis
from sqlalchemy.orm import Session

if __package__ in {None, ""}:
    sys.path.append(str(Path(__file__).resolve().parents[1]))
    __package__ = "app"

from . import use_cases
from .cache import get_redis_client
from .database import Base, engine, get_db
from .events import publisher
from .models import BookStatus
from .schemas import BookCreate, BookRead, BookUpdate, StockAdjustment


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize application resources on startup and release them on shutdown."""
    Base.metadata.create_all(bind=engine)
    yield
    publisher.close()


app = FastAPI(
    title="Book Store MySQL API",
    description="FastAPI bookstore inventory API backed by MySQL.",
    version="0.2.0",
    lifespan=lifespan,
)


@app.get("/")
async def root() -> dict[str, str]:
    """Return a simple message confirming that the bookstore API is running."""
    return {"message": "Book Store MySQL API is running"}


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Expose a lightweight health check endpoint for uptime monitoring."""
    return {"status": "ok"}


@app.post("/books", response_model=BookRead, status_code=status.HTTP_201_CREATED)
async def create_book(
    payload: BookCreate,
    db: Annotated[Session, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis_client)],
) -> BookRead:
    """Create a new book, persist it in MySQL, invalidate cached lists, and publish a creation event."""
    return BookRead.model_validate(
        use_cases.create_book(db, redis_client, publisher, payload)
    )


@app.get("/books", response_model=list[BookRead])
async def list_books(
    db: Annotated[Session, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis_client)],
    search: Annotated[
        str | None,
        Query(description="Search title, author, ISBN, or genre."),
    ] = None,
    genre: Annotated[str | None, Query(description="Filter by exact genre.")] = None,
    status_filter: Annotated[
        BookStatus | None,
        Query(alias="status", description="Filter by book status."),
    ] = None,
) -> list[BookRead]:
    """List books with optional filters, using Redis cache when available and tracking search terms."""
    books = use_cases.list_books(
        db,
        redis_client,
        search=search,
        genre=genre,
        status_filter=status_filter,
    )
    return [BookRead.model_validate(book) for book in books]


@app.get("/books/{book_id}", response_model=BookRead)
async def get_book(
    book_id: int,
    db: Annotated[Session, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis_client)],
) -> BookRead:
    """Return one book by id, preferring Redis cache and falling back to MySQL on cache misses."""
    return BookRead.model_validate(use_cases.get_book(db, redis_client, book_id))


@app.put("/books/{book_id}", response_model=BookRead)
async def replace_book(
    book_id: int,
    payload: BookCreate,
    db: Annotated[Session, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis_client)],
) -> BookRead:
    """Replace every editable field of an existing book and publish an update event."""
    return BookRead.model_validate(
        use_cases.replace_book(db, redis_client, publisher, book_id, payload)
    )


@app.patch("/books/{book_id}", response_model=BookRead)
async def update_book(
    book_id: int,
    payload: BookUpdate,
    db: Annotated[Session, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis_client)],
) -> BookRead:
    """Partially update an existing book, invalidate related cache entries, and publish an update event."""
    return BookRead.model_validate(
        use_cases.update_book(db, redis_client, publisher, book_id, payload)
    )


@app.post("/books/{book_id}/restock", response_model=BookRead)
async def restock_book(
    book_id: int,
    payload: StockAdjustment,
    db: Annotated[Session, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis_client)],
) -> BookRead:
    """Increase a book's stock, refresh its availability status, clear cache, and publish a restock event."""
    return BookRead.model_validate(
        use_cases.restock_book(
            db,
            redis_client,
            publisher,
            book_id,
            payload.quantity,
        )
    )


@app.post("/books/{book_id}/sell", response_model=BookRead)
async def sell_book(
    book_id: int,
    payload: StockAdjustment,
    db: Annotated[Session, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis_client)],
) -> BookRead:
    """Sell copies of a book, reduce stock, update availability, clear cache, and publish sale events."""
    return BookRead.model_validate(
        use_cases.sell_book(db, redis_client, publisher, book_id, payload.quantity)
    )


@app.delete("/books/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_book(
    book_id: int,
    db: Annotated[Session, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis_client)],
) -> None:
    """Delete a book from MySQL, invalidate cache, and publish a deletion event."""
    use_cases.delete_book(db, redis_client, publisher, book_id)


@app.get("/analytics/top-searches")
async def top_searches(
    redis_client: Annotated[Redis, Depends(get_redis_client)],
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> list[dict[str, int | str]]:
    """Return the most frequent book search terms tracked in Redis."""
    return use_cases.get_top_searches(redis_client, limit=limit)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8001, reload=True)
