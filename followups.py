import sqlite3
from datetime import date

from database import DatabaseError, connect_database


class FollowUpError(DatabaseError):
    pass


def _validate_owner(owner):
    if not isinstance(owner, str) or not owner.strip():
        raise FollowUpError("A signed-in account is required to manage follow-ups.")
    return owner.strip()


def create_follow_up(owner, customer, title, due_date, details=""):
    owner = _validate_owner(owner)
    if not isinstance(customer, str) or not customer.strip():
        raise FollowUpError("Enter a customer or contact name for this follow-up.")
    if not isinstance(title, str) or not title.strip():
        raise FollowUpError("Enter a follow-up title.")
    if len(title.strip()) > 120:
        raise FollowUpError("Follow-up titles must be 120 characters or fewer.")
    if not isinstance(details, str) or len(details.strip()) > 1000:
        raise FollowUpError("Follow-up notes must be 1,000 characters or fewer.")

    if isinstance(due_date, date):
        due_date_value = due_date.isoformat()
    elif isinstance(due_date, str):
        try:
            due_date_value = date.fromisoformat(due_date).isoformat()
        except ValueError as error:
            raise FollowUpError("Enter a valid follow-up date.") from error
    else:
        raise FollowUpError("Enter a valid follow-up date.")

    connection = connect_database()
    try:
        cursor = connection.execute(
            """
            INSERT INTO follow_up_tasks
                (owner, customer, title, details, due_date)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                owner,
                customer.strip(),
                title.strip(),
                details.strip(),
                due_date_value,
            ),
        )
        connection.commit()
        return cursor.lastrowid
    except sqlite3.Error as error:
        connection.rollback()
        raise FollowUpError(f"Could not save the follow-up: {error}") from error
    finally:
        connection.close()


def list_follow_ups(owner):
    owner = _validate_owner(owner)
    connection = connect_database()
    try:
        rows = connection.execute(
            """
            SELECT id, customer, title, details, due_date, is_complete
            FROM follow_up_tasks
            WHERE owner = ?
            ORDER BY is_complete ASC, due_date ASC, id DESC
            """,
            (owner,),
        ).fetchall()
    except sqlite3.Error as error:
        raise FollowUpError(f"Could not load follow-ups: {error}") from error
    finally:
        connection.close()

    return [
        {
            "id": row[0],
            "customer": row[1],
            "title": row[2],
            "details": row[3],
            "due_date": row[4],
            "is_complete": bool(row[5]),
        }
        for row in rows
    ]


def set_follow_up_completed(owner, task_id, completed):
    owner = _validate_owner(owner)
    if not isinstance(task_id, int) or task_id <= 0:
        raise FollowUpError("Choose a valid follow-up.")
    if not isinstance(completed, bool):
        raise FollowUpError("Follow-up status must be complete or open.")

    connection = connect_database()
    try:
        cursor = connection.execute(
            """
            UPDATE follow_up_tasks
            SET is_complete = ?
            WHERE owner = ? AND id = ?
            """,
            (int(completed), owner, task_id),
        )
        if cursor.rowcount != 1:
            raise FollowUpError("That follow-up could not be found.")
        connection.commit()
    except sqlite3.Error as error:
        connection.rollback()
        raise FollowUpError(f"Could not update the follow-up: {error}") from error
    finally:
        connection.close()


def delete_follow_up(owner, task_id):
    owner = _validate_owner(owner)
    if not isinstance(task_id, int) or task_id <= 0:
        raise FollowUpError("Choose a valid follow-up.")

    connection = connect_database()
    try:
        cursor = connection.execute(
            "DELETE FROM follow_up_tasks WHERE owner = ? AND id = ?",
            (owner, task_id),
        )
        if cursor.rowcount != 1:
            raise FollowUpError("That follow-up could not be found.")
        connection.commit()
    except sqlite3.Error as error:
        connection.rollback()
        raise FollowUpError(f"Could not delete the follow-up: {error}") from error
    finally:
        connection.close()
