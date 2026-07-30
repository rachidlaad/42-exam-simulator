"""Authentication for the deliberately local exam account."""

VALID_LOGIN = "exam"
VALID_PASSWORD = "exam"


def authenticate(login: str, password: str) -> bool:
    """Return whether the fixed local credentials are correct."""
    return login == VALID_LOGIN and password == VALID_PASSWORD

