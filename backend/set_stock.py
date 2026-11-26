import sys
from db import get_conn

# Usage: python set_stock.py "Denim Jacket" 0
name, stock = sys.argv[1], int(sys.argv[2])

conn = get_conn()
cur = conn.execute("UPDATE products SET stock = ? WHERE name = ?", (stock, name))
conn.commit()
print(f"Updated {cur.rowcount} row(s)")
for row in conn.execute("SELECT id, name, stock FROM products"):
    print(dict(row))
conn.close()