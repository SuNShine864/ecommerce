"""Part 1 schema (no-op on an existing Part 1 database)"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # IF NOT EXISTS: fresh DBs get the tables, existing Part 1 DBs are left untouched.
    op.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id   INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        )""")
    op.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            description TEXT NOT NULL,
            price       REAL NOT NULL CHECK (price >= 0),
            image_url   TEXT,
            category_id INTEGER NOT NULL REFERENCES categories(id)
        )""")
    op.execute("CREATE INDEX IF NOT EXISTS idx_products_name ON products(name)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_products_category ON products(category_id)")


def downgrade():
    op.execute("DROP TABLE IF EXISTS products")
    op.execute("DROP TABLE IF EXISTS categories")