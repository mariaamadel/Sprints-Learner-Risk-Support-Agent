"""Database access. The only package that knows SQL exists."""
from .connection import connect, execute_script, fetch_all, fetch_one  # noqa: F401
