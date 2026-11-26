"""users, carts, cart_items, products.stock"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    # Existing product rows are kept; they all get stock = 20.
    op.execute("ALTER TABLE products ADD COLUMN stock INTEGER NOT NULL DEFAULT 20 CHECK (stock >= 0)")
    op.execute("""
        CREATE TABLE users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            email         TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
    op.execute("""
        CREATE TABLE carts (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
    op.execute("""
        CREATE TABLE cart_items (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            cart_id    INTEGER NOT NULL REFERENCES carts(id) ON DELETE CASCADE,
            product_id INTEGER NOT NULL REFERENCES products(id),
            quantity   INTEGER NOT NULL CHECK (quantity > 0),
            UNIQUE (cart_id, product_id)
        )""")


def downgrade():
    op.execute("DROP TABLE cart_items")
    op.execute("DROP TABLE carts")
    op.execute("DROP TABLE users")
    op.execute("ALTER TABLE products DROP COLUMN stock")   # needs SQLite 3.35+