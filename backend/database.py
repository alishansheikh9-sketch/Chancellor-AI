"""
backend/database.py
SQLAlchemy engine + session factory.
Uses SQLite locally (file: chancellor.db).
Swap DATABASE_URL for SQL Server in production:
  mssql+pyodbc://user:pass@host/db?driver=ODBC+Driver+17+for+SQL+Server
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./chancellor.db")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency — yields a DB session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
