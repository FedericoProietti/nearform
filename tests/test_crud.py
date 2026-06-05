from decimal import Decimal
import pytest
from app import crud
from app.schemas import BookCreate, BookUpdate
from app.models import BookStatus

def test_calculate_status():
    """Verify that book status is calculated correctly from stock quantity."""
    assert crud.calculate_status(10) == BookStatus.AVAILABLE
    assert crud.calculate_status(0) == BookStatus.OUT_OF_STOCK
    assert crud.calculate_status(10, BookStatus.DISCONTINUED) == BookStatus.DISCONTINUED
    assert crud.calculate_status(0, BookStatus.DISCONTINUED) == BookStatus.DISCONTINUED

def test_create_book(db):
    """Verify that a new book is saved with the expected id, title, and initial status."""
    payload = BookCreate(
        title="Test Book",
        author="Test Author",
        isbn="1234567890",
        genre="Test Genre",
        price=Decimal("19.99"),
        stock=10
    )
    book = crud.create_book(db, payload)
    assert book.id is not None
    assert book.title == "Test Book"
    assert book.status == BookStatus.AVAILABLE

def test_get_book(db):
    """Verify that an existing book can be retrieved by id."""
    payload = BookCreate(
        title="Test Book",
        author="Test Author",
        isbn="1234567890",
        genre="Test Genre",
        price=Decimal("19.99"),
        stock=10
    )
    book = crud.create_book(db, payload)
    retrieved_book = crud.get_book(db, book.id)
    assert retrieved_book.id == book.id
    assert retrieved_book.title == "Test Book"

def test_get_book_by_isbn(db):
    """Verify that an existing book can be retrieved by ISBN."""
    isbn = "1234567890"
    payload = BookCreate(
        title="Test Book",
        author="Test Author",
        isbn=isbn,
        genre="Test Genre",
        price=Decimal("19.99"),
        stock=10
    )
    crud.create_book(db, payload)
    book = crud.get_book_by_isbn(db, isbn)
    assert book is not None
    assert book.isbn == isbn

def test_list_books(db):
    """Verify full book listing and filters by search text, genre, and status."""
    b1 = BookCreate(title="Apple", author="A", isbn="1111111111", genre="G1", price=Decimal("10"), stock=1)
    b2 = BookCreate(title="Banana", author="B", isbn="2222222222", genre="G2", price=Decimal("10"), stock=0)
    crud.create_book(db, b1)
    crud.create_book(db, b2)
    
    books = crud.list_books(db)
    assert len(books) == 2
    
    books = crud.list_books(db, search="Apple")
    assert len(books) == 1
    assert books[0].title == "Apple"
    
    books = crud.list_books(db, genre="G2")
    assert len(books) == 1
    assert books[0].title == "Banana"
    
    books = crud.list_books(db, status=BookStatus.OUT_OF_STOCK)
    assert len(books) == 1
    assert books[0].title == "Banana"

def test_update_book(db):
    """Verify that a partial update changes fields and stock-derived status."""
    payload = BookCreate(
        title="Test Book",
        author="Test Author",
        isbn="1234567890",
        genre="Test Genre",
        price=Decimal("19.99"),
        stock=10
    )
    book = crud.create_book(db, payload)
    
    update_payload = BookUpdate(title="Updated Title", stock=0)
    updated_book = crud.update_book(db, book, update_payload)
    
    assert updated_book.title == "Updated Title"
    assert updated_book.stock == 0
    assert updated_book.status == BookStatus.OUT_OF_STOCK

def test_delete_book(db):
    """Verify that a deleted book can no longer be retrieved from the database."""
    payload = BookCreate(
        title="Test Book",
        author="Test Author",
        isbn="1234567890",
        genre="Test Genre",
        price=Decimal("19.99"),
        stock=10
    )
    book = crud.create_book(db, payload)
    crud.delete_book(db, book)
    assert crud.get_book(db, book.id) is None
