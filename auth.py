import hashlib
import hmac
import re
import secrets
import sqlite3

from database import DatabaseError, connect_database


PASSWORD_ITERATIONS = 310_000
MIN_PASSWORD_LENGTH = 10
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^\+?[\d\s().-]+$")


class AuthenticationError(ValueError):
    pass


def normalize_identifier(identifier):
    if not isinstance(identifier, str):
        raise AuthenticationError("Enter a valid email address or phone number.")

    value = identifier.strip()
    if EMAIL_PATTERN.fullmatch(value):
        return value.lower()

    if PHONE_PATTERN.fullmatch(value):
        digits = re.sub(r"\D", "", value)
        if 7 <= len(digits) <= 15:
            return f"+{digits}"

    raise AuthenticationError("Enter a valid email address or phone number.")


def _password_digest(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PASSWORD_ITERATIONS,
        dklen=32,
    )


def _validate_profile(display_name, topic_context):
    if not isinstance(display_name, str) or not display_name.strip():
        raise AuthenticationError("Enter your name to create an account.")
    if len(display_name.strip()) > 80:
        raise AuthenticationError("Your name must be 80 characters or fewer.")
    if not isinstance(topic_context, str) or not topic_context.strip():
        raise AuthenticationError(
            "Add at least one interest, goal, or support topic."
        )
    if len(topic_context.strip()) > 1500:
        raise AuthenticationError(
            "Your interests and goals must be 1,500 characters or fewer."
        )

    return display_name.strip(), topic_context.strip()


def register_user(identifier, password, display_name, topic_context):
    normalized_identifier = normalize_identifier(identifier)
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
        raise AuthenticationError(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters long."
        )
    if len(password) > 1024:
        raise AuthenticationError("Password is too long.")

    display_name, topic_context = _validate_profile(display_name, topic_context)
    salt = secrets.token_bytes(16)
    password_hash = _password_digest(password, salt)
    connection = connect_database()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO app_users
                (
                    identifier,
                    normalized_identifier,
                    password_salt,
                    password_hash,
                    display_name,
                    topic_context
                )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                identifier.strip(),
                normalized_identifier,
                salt.hex(),
                password_hash.hex(),
                display_name,
                topic_context,
            ),
        )
        connection.commit()
    except sqlite3.IntegrityError as error:
        connection.rollback()
        raise AuthenticationError(
            "An account already exists for that email address or phone number."
        ) from error
    except sqlite3.Error as error:
        connection.rollback()
        raise DatabaseError(f"Could not create the account: {error}") from error
    finally:
        cursor.close()
        connection.close()

    return normalized_identifier


def update_user_profile(identifier, display_name, topic_context):
    normalized_identifier = normalize_identifier(identifier)
    display_name, topic_context = _validate_profile(display_name, topic_context)
    connection = connect_database()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            UPDATE app_users
            SET display_name = ?, topic_context = ?
            WHERE normalized_identifier = ?
            """,
            (display_name, topic_context, normalized_identifier),
        )
        if cursor.rowcount != 1:
            raise DatabaseError("Account profile could not be updated.")
        connection.commit()
    except sqlite3.Error as error:
        connection.rollback()
        raise DatabaseError(f"Could not update the account profile: {error}") from error
    finally:
        cursor.close()
        connection.close()

    return {"display_name": display_name, "topic_context": topic_context}


def get_user_profile(identifier):
    normalized_identifier = normalize_identifier(identifier)
    connection = connect_database()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            SELECT display_name, topic_context
            FROM app_users
            WHERE normalized_identifier = ?
            """,
            (normalized_identifier,),
        )
        row = cursor.fetchone()
    except sqlite3.Error as error:
        raise DatabaseError(f"Could not load the account profile: {error}") from error
    finally:
        cursor.close()
        connection.close()

    if row is None:
        raise DatabaseError("Could not load the account profile.")

    return {
        "display_name": row[0] or "",
        "topic_context": row[1] or "",
    }


def authenticate_user(identifier, password):
    normalized_identifier = normalize_identifier(identifier)
    if not isinstance(password, str) or not password:
        return None

    connection = connect_database()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            SELECT password_salt, password_hash
            FROM app_users
            WHERE normalized_identifier = ?
            """,
            (normalized_identifier,),
        )
        row = cursor.fetchone()
    except sqlite3.Error as error:
        raise DatabaseError(f"Could not verify the account: {error}") from error
    finally:
        cursor.close()
        connection.close()

    if row is None:
        return None

    salt = bytes.fromhex(row[0])
    expected_hash = bytes.fromhex(row[1])
    actual_hash = _password_digest(password, salt)
    return normalized_identifier if hmac.compare_digest(actual_hash, expected_hash) else None
