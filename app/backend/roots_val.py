import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent/"database"/"roots.db"


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DB_PATH)


def init_db():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS trusted_roots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                root_path TEXT NOT NULL UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


def add_root(path: str):
    root = Path(path).resolve()

    if not root.exists() or not root.is_dir():
        raise ValueError("Invalid directory")

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO trusted_roots (name, root_path)
            VALUES (?, ?)
            """,
            (root.name, str(root))
        )


def get_roots():
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, name, root_path FROM trusted_roots"
        ).fetchall()

    return [
        {"id": row[0], "name": row[1], "path": row[2]}
        for row in rows
    ]


def delete_table():
    with get_connection() as conn:
        conn.execute(
            "DROP TABLE trusted_roots;"
        )


def is_trusted(path: str):
    requested = Path(path).resolve()

    for root in get_roots():
        allowed = Path(root["path"]).resolve()

        try:
            requested.relative_to(allowed)
            return True
        except ValueError:
            continue

    return False
