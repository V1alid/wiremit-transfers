import os

import psycopg
from psycopg.rows import dict_row

# Settings come from the environment only (see .env.example); no defaults for secrets.
CONNINFO = psycopg.conninfo.make_conninfo(
    host=os.getenv("DB_HOST", "localhost"),
    port=os.getenv("DB_PORT", "5432"),
    dbname=os.getenv("DB_NAME", "wiremit"),
    user=os.getenv("DB_USER", "wiremit"),
    password=os.getenv("DB_PASSWORD", ""),
    connect_timeout=3,
)


def connect():
    return psycopg.connect(CONNINFO, row_factory=dict_row)


def get_conn():
    """FastAPI dependency: one connection (and transaction) per request.

    Leaving the `with` block commits, or rolls back if the request raised.
    shortcut: a new connection per request, switch to psycopg_pool under real load.
    """
    with connect() as conn:
        yield conn
