import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path


DB_PATH = Path(__file__).resolve().parent / "data" / "conversation_memory.sqlite3"
MAX_MEMORY_MESSAGES = 8


class MemoryStoreError(RuntimeError):
    pass


@contextmanager
def _connection():
    connection = None
    try:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(DB_PATH, timeout=5)
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner TEXT NOT NULL DEFAULT '',
                customer TEXT NOT NULL,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        columns = {
            row[1] for row in connection.execute("PRAGMA table_info(messages)")
        }
        if "owner" not in columns:
            connection.execute(
                "ALTER TABLE messages ADD COLUMN owner TEXT NOT NULL DEFAULT ''"
            )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS messages_by_customer
            ON messages (customer, id)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS messages_by_owner_customer
            ON messages (owner, customer, id)
            """
        )
        connection.commit()
        yield connection
        connection.commit()
    except (OSError, sqlite3.Error) as error:
        if connection is not None:
            connection.rollback()
        raise MemoryStoreError(
            f"Local conversation memory could not be accessed: {error}"
        ) from error
    finally:
        if connection is not None:
            connection.close()


def new_conversation_id():
    return uuid.uuid4().hex


def save_message(customer, conversation_id, role, content, owner=""):
    if not customer or not conversation_id or role not in ("user", "assistant"):
        raise ValueError("A customer, conversation ID, and valid role are required.")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Message content must not be empty.")

    with _connection() as connection:
        connection.execute(
            """
            INSERT INTO messages (owner, customer, conversation_id, role, content)
            VALUES (?, ?, ?, ?, ?)
            """,
            (owner, customer, conversation_id, role, content),
        )


def load_recent_messages(
    customer,
    exclude_conversation_id,
    limit=MAX_MEMORY_MESSAGES,
    owner=""
):
    if not customer:
        raise ValueError("A customer is required.")
    if limit <= 0:
        return []

    with _connection() as connection:
        rows = connection.execute(
            """
            SELECT role, content
            FROM messages
            WHERE owner = ? AND customer = ? AND conversation_id != ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (owner, customer, exclude_conversation_id, limit),
        ).fetchall()

    return [{"role": role, "content": content} for role, content in reversed(rows)]


def count_messages(customer, owner=""):
    if not customer:
        raise ValueError("A customer is required.")

    with _connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) FROM messages WHERE owner = ? AND customer = ?",
            (owner, customer),
        ).fetchone()

    return row[0]


def delete_conversation(customer, conversation_id, owner=""):
    if not customer or not conversation_id:
        raise ValueError("A customer and conversation ID are required.")

    with _connection() as connection:
        cursor = connection.execute(
            """
            DELETE FROM messages
            WHERE owner = ? AND customer = ? AND conversation_id = ?
            """,
            (owner, customer, conversation_id),
        )

    return cursor.rowcount