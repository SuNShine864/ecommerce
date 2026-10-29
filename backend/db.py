import sqlite3
from pathlib import Path
BASE=Path(__file__).parent
DB_PATH = BASE / "shop.db"
def get_conn():
    conn=sqlite3.connect(DB_PATH)
    conn.row_factory=sqlite3.Row
    return conn
def init_db():
    conn=get_conn()
    conn.executescript((BASE/"schema.sql").read_text())
    conn.executescript((BASE/"seed.sql").read_text())
    conn.commit()
    conn.close()
if __name__ == "__main__":
    init_db()
    print("Database initialised at",DB_PATH)