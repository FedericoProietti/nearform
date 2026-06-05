import os
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


def get_database_url() -> str:
    host = os.getenv("DB_HOST", "127.0.0.1")
    port = os.getenv("DB_PORT", "3307")
    name = os.getenv("DB_NAME", "bookstore")
    user = os.getenv("DB_USER", "bookstore_user")
    password = os.getenv("DB_PASSWORD", "bookstore_password")
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{name}"


engine = create_engine(
    get_database_url(),
    pool_pre_ping=True,
    pool_recycle=3600,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
