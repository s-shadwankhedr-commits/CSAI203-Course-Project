# Imports
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from sqlalchemy.engine import Engine

# Extensions
db = SQLAlchemy()


# set_sqlite_pragmas
@event.listens_for(Engine, "connect")
def set_sqlite_pragmas(dbapi_connection, connection_record):
    """Wait for locks instead of failing, and let readers work during a write."""
    if dbapi_connection.__class__.__module__.startswith("sqlite3"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA busy_timeout=10000")
        try:
            cursor.execute("PRAGMA journal_mode=WAL")
        except Exception:
            pass  # in-memory databases cannot use WAL
        cursor.close()
