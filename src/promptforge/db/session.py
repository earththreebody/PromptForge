from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session, scoped_session
from sqlalchemy.pool import StaticPool
from pathlib import Path
from contextlib import contextmanager
from typing import Optional
from promptforge.config.settings import DB_URL
from promptforge.models import Base


class Database:
    """Centralized database session manager with proper lifecycle management."""

    _engine = None
    _session_factory = None
    _scoped_session = None

    @classmethod
    def initialize(cls, db_url: str = DB_URL):
        """Initialize database engine and session factory.

        Args:
            db_url: Database connection URL
        """
        if cls._engine:
            return

        # Ensure directory exists for SQLite
        if db_url.startswith("sqlite:///"):
            path = db_url.replace("sqlite:///", "")
            if path != ":memory:":
                Path(path).parent.mkdir(parents=True, exist_ok=True)

        # Configure engine with appropriate settings
        engine_kwargs = {"echo": False}

        # For SQLite, use special connection settings
        if db_url.startswith("sqlite"):
            engine_kwargs["connect_args"] = {"check_same_thread": False}
            # Use StaticPool for in-memory databases
            if ":memory:" in db_url:
                engine_kwargs["poolclass"] = StaticPool

        cls._engine = create_engine(db_url, **engine_kwargs)

        # Enable foreign keys for SQLite
        if db_url.startswith("sqlite"):

            @event.listens_for(cls._engine, "connect")
            def set_sqlite_pragma(dbapi_conn, connection_record):
                cursor = dbapi_conn.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

        # Create tables
        Base.metadata.create_all(cls._engine)

        # Create session factory with proper configuration
        cls._session_factory = sessionmaker(
            bind=cls._engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,  # Prevent lazy loading after commit
        )

        # Use scoped_session for thread-safe access
        cls._scoped_session = scoped_session(cls._session_factory)

    @classmethod
    def get_session(cls) -> Session:
        """Get a new session instance.

        Warning: Caller is responsible for closing the session.
        Consider using get_scoped_session() or session_scope() instead.
        """
        if not cls._session_factory:
            cls.initialize()
        return cls._session_factory()

    @classmethod
    def get_scoped_session(cls) -> Session:
        """Get thread-local scoped session.

        Returns the same session instance for the current thread.
        Automatically handles cleanup when thread ends.
        """
        if not cls._scoped_session:
            cls.initialize()
        return cls._scoped_session()

    @classmethod
    @contextmanager
    def session_scope(cls):
        """Provide a transactional scope around a series of operations.

        Usage:
            with Database.session_scope() as session:
                # do work with session
                # commit happens automatically if no exception
        """
        session = cls.get_session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    @classmethod
    def close_scoped_session(cls):
        """Close the current scoped session."""
        if cls._scoped_session:
            cls._scoped_session.remove()

    @classmethod
    def reset(cls):
        """Reset database state (for testing)."""
        if cls._scoped_session:
            cls._scoped_session.remove()
        if cls._engine:
            cls._engine.dispose()
        cls._engine = None
        cls._session_factory = None
        cls._scoped_session = None


# Convenience function for dependency injection
def get_db():
    """Generator function for session management (FastAPI style)."""
    db = Database.get_session()
    try:
        yield db
    finally:
        db.close()
