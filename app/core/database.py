"""
Database engine and session management for Azure SQL Database.

Provides the primary SQLAlchemy engine using the mssql+pyodbc dialect.
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.config import settings

# Primary SQLAlchemy engine for Azure SQL
# Uses fast_executemany to optimize bulk inserts
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=3600,
    # Avoid connection pool issues on intermittent network failures
    connect_args={"timeout": 30}
)

# Thread-local session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    """Dependency for providing a database session to FastAPI routes."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
