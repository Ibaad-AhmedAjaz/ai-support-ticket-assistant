
import os
import sqlite3

from contextlib import contextmanager
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = BASE_DIR / "data" / "reviews.db"


def get_database_path():
    """Return the configured database path."""

    return Path(
        os.getenv(
            "REVIEW_DB_PATH",
            str(DB_PATH)
        )
    )


@contextmanager
def get_connection():
    """Open and safely close a database connection."""

    database_path = get_database_path()

    database_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = sqlite3.connect(database_path)

    try:
        yield connection

        connection.commit()

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()


def initialize_database():
    """Initialize and migrate the reviews database."""

    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS reviews (
                ticket_id TEXT PRIMARY KEY,
                recommendation TEXT NOT NULL,
                status TEXT NOT NULL,
                reviewer_comment TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                session_id TEXT
            )
        """)

        # Inspect the existing database schema
        cursor = connection.execute(
            "PRAGMA table_info(reviews)"
        )

        existing_columns = [
            row[1]
            for row in cursor.fetchall()
        ]

        # Migrate older databases without deleting records
        if "session_id" not in existing_columns:

            connection.execute("""
                ALTER TABLE reviews
                ADD COLUMN session_id TEXT
            """)

        # Improve session-based history queries
        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_reviews_session_updated
            ON reviews (session_id, updated_at)
        """)


def save_recommendation(
    ticket_id: str,
    recommendation: str,
    session_id: str
):
    """Save a recommendation belonging to a session."""

    with get_connection() as connection:

        connection.execute("""
            INSERT INTO reviews (
                ticket_id,
                recommendation,
                status,
                session_id
            )
            VALUES (?, ?, 'pending', ?)
        """, (
            ticket_id,
            recommendation,
            session_id
        ))


def update_review(
    ticket_id: str,
    status: str,
    session_id: str,
    reviewer_comment: str | None = None,
    recommendation: str | None = None
):
    """Update a review only if the session owns it."""

    with get_connection() as connection:

        cursor = connection.execute("""
            UPDATE reviews
            SET status = ?,
                reviewer_comment = ?,
                recommendation = COALESCE(?, recommendation),
                updated_at = CURRENT_TIMESTAMP
            WHERE ticket_id = ?
              AND session_id = ?
        """, (
            status,
            reviewer_comment,
            recommendation,
            ticket_id,
            session_id
        ))

        return cursor.rowcount > 0


def get_reviews(session_id: str):
    """Retrieve reviews belonging to the current session."""

    with get_connection() as connection:

        cursor = connection.execute("""
            SELECT ticket_id,
                   recommendation,
                   status,
                   reviewer_comment,
                   updated_at
            FROM reviews
            WHERE session_id = ?
            ORDER BY updated_at DESC
        """, (
            session_id,
        ))

        columns = [
            "ticket_id",
            "recommendation",
            "status",
            "reviewer_comment",
            "updated_at"
        ]

        return [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]
