import sqlite3
from pathlib import Path

BASE = Path(__file__).parent
DB_PATH = BASE / "shop.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")   # SQLite ignores foreign keys unless enabled
    return conn

def seed_if_empty():
    """Load sample data only into an empty catalogue. Schema comes from `alembic upgrade head`."""
    conn = get_conn()
    try:
        count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if count:
            print(f"Products already present ({count}), skipping seed.")
            return
        conn.executescript((BASE / "seed.sql").read_text())
        conn.commit()
        print("Sample data loaded.")
    except sqlite3.OperationalError as e:
        print("Database error:", e, "\nRun `alembic upgrade head` first.")
    finally:
        conn.close()


if __name__ == "__main__":
    seed_if_empty()