import sqlite3
from pathlib import Path


DB_PATH = Path(__file__).resolve().parent / "data" / "accounts.sqlite3"


class DatabaseError(RuntimeError):
    pass


def initialize_auth_database():
    connection = None
    try:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(DB_PATH, timeout=5)
        connection.execute("PRAGMA busy_timeout = 5000")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS app_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                identifier TEXT NOT NULL,
                normalized_identifier TEXT NOT NULL UNIQUE,
                password_salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                display_name TEXT NOT NULL DEFAULT '',
                topic_context TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        columns = {
            row[1] for row in connection.execute("PRAGMA table_info(app_users)")
        }
        if "display_name" not in columns:
            connection.execute(
                "ALTER TABLE app_users ADD COLUMN display_name TEXT NOT NULL DEFAULT ''"
            )
        if "topic_context" not in columns:
            connection.execute(
                "ALTER TABLE app_users ADD COLUMN topic_context TEXT NOT NULL DEFAULT ''"
            )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS follow_up_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner TEXT NOT NULL,
                customer TEXT NOT NULL,
                title TEXT NOT NULL,
                details TEXT NOT NULL DEFAULT '',
                due_date TEXT NOT NULL,
                is_complete INTEGER NOT NULL DEFAULT 0
                    CHECK (is_complete IN (0, 1)),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS follow_up_tasks_by_owner_status_due
            ON follow_up_tasks (owner, is_complete, due_date)
            """
        )
        connection.commit()
    except (OSError, sqlite3.Error) as error:
        if connection is not None:
            connection.rollback()
        raise DatabaseError(
            f"Local account storage could not be initialized: {error}"
        ) from error
    finally:
        if connection is not None:
            connection.close()


def connect_database():
    try:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(DB_PATH, timeout=5)
        connection.execute("PRAGMA busy_timeout = 5000")
        return connection
    except (OSError, sqlite3.Error) as error:
        raise DatabaseError(
            f"Local account storage could not be accessed: {error}"
        ) from error
