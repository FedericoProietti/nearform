import pytest
from fastapi import status
from app.models import BookStatus

def test_root(client):
    response = client.get("/")
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"message": "Book Store MySQL API is running"}

def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"status": "ok"}

def test_create_book_api(client, mock_kafka):
    payload = {
        "title": "API Book",
        "author": "API Author",
        "isbn": "9876543210",
        "genre": "API Genre",
        "price": "29.99",
        "stock": 5
    }
    response = client.post("/books", json=payload)
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["title"] == "API Book"
    assert data["id"] is not None
    assert data["status"] == BookStatus.AVAILABLE.value

def test_list_books_api(client):
    # Pre-populate some books using another API call or DB (here we use API)
    client.post("/books", json={
        "title": "Book 1", "author": "A1", "isbn": "1111111111", "genre": "G1", "price": "10.00", "stock": 5
    })
    client.post("/books", json={
        "title": "Book 2", "author": "A2", "isbn": "2222222222", "genre": "G2", "price": "15.00", "stock": 0
    })
    
    response = client.get("/books")
    assert response.status_code == status.HTTP_200_OK
    assert len(response.json()) >= 2

def test_get_book_api(client):
    resp = client.post("/books", json={
        "title": "Get Book", "author": "A", "isbn": "3333333333", "genre": "G", "price": "10.00", "stock": 5
    })
    book_id = resp.json()["id"]
    
    response = client.get(f"/books/{book_id}")
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["title"] == "Get Book"

def test_get_book_not_found(client):
    response = client.get("/books/9999")
    assert response.status_code == status.HTTP_404_NOT_FOUND

def test_update_book_api(client, mock_kafka):
    resp = client.post("/books", json={
        "title": "Old Title", "author": "A", "isbn": "4444444444", "genre": "G", "price": "10.00", "stock": 5
    })
    book_id = resp.json()["id"]
    
    response = client.patch(f"/books/{book_id}", json={"title": "New Title"})
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["title"] == "New Title"

def test_delete_book_api(client, mock_kafka):
    resp = client.post("/books", json={
        "title": "To Delete", "author": "A", "isbn": "5555555555", "genre": "G", "price": "10.00", "stock": 5
    })
    book_id = resp.json()["id"]
    
    response = client.delete(f"/books/{book_id}")
    assert response.status_code == status.HTTP_204_NO_CONTENT
    
    response = client.get(f"/books/{book_id}")
    assert response.status_code == status.HTTP_404_NOT_FOUND

def test_restock_book_api(client, mock_kafka):
    resp = client.post("/books", json={
        "title": "Restock Me", "author": "A", "isbn": "6666666666", "genre": "G", "price": "10.00", "stock": 0
    })
    book_id = resp.json()["id"]
    assert resp.json()["status"] == BookStatus.OUT_OF_STOCK.value
    
    response = client.post(f"/books/{book_id}/restock", json={"quantity": 10})
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["stock"] == 10
    assert response.json()["status"] == BookStatus.AVAILABLE.value

def test_sell_book_api(client, mock_kafka):
    resp = client.post("/books", json={
        "title": "Sell Me", "author": "A", "isbn": "7777777777", "genre": "G", "price": "10.00", "stock": 10
    })
    book_id = resp.json()["id"]
    
    response = client.post(f"/books/{book_id}/sell", json={"quantity": 10})
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["stock"] == 0
    assert response.json()["status"] == BookStatus.OUT_OF_STOCK.value

def test_sell_book_insufficient_stock(client):
    resp = client.post("/books", json={
        "title": "Sell Me", "author": "A", "isbn": "8888888888", "genre": "G", "price": "10.00", "stock": 5
    })
    book_id = resp.json()["id"]
    
    response = client.post(f"/books/{book_id}/sell", json={"quantity": 10})
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "Not enough stock" in response.json()["detail"]
