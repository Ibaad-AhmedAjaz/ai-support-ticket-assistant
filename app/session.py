
import os
import re
import secrets

from dotenv import load_dotenv
from fastapi import Request, Response


load_dotenv()


SESSION_COOKIE_NAME = "support_session"

SESSION_MAX_AGE = 60 * 60 * 24 * 7

SESSION_COOKIE_SECURE = (
    os.getenv(
        "SESSION_COOKIE_SECURE",
        "false"
    ).lower() == "true"
)


SESSION_ID_PATTERN = re.compile(
    r"^[A-Za-z0-9_-]{43}$"
)


def generate_session_id():
    """Generate a cryptographically secure session ID."""

    return secrets.token_urlsafe(32)


def is_valid_session_id(session_id: str):
    """Validate the format of a session identifier."""

    if not isinstance(session_id, str):
        return False

    return (
        SESSION_ID_PATTERN.fullmatch(
            session_id
        ) is not None
    )


def get_or_create_session(
    request: Request,
    response: Response
):
    """Retrieve an existing session or create a new one."""

    session_id = request.cookies.get(
        SESSION_COOKIE_NAME
    )

    if is_valid_session_id(session_id):
        return session_id

    session_id = generate_session_id()

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_id,
        max_age=SESSION_MAX_AGE,
        httponly=True,
        secure=SESSION_COOKIE_SECURE,
        samesite="lax",
        path="/"
    )

    return session_id
