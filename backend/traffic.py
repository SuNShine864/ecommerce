"""Generate mixed traffic. Usage: python traffic.py [rounds]"""
import json
import random
import sys
import time
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

BASE = "http://localhost:8000"
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"} if data else {}
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with opener.open(req, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 30
email = f"load{int(time.time())}@test.com"
print("register:", call("POST", "/api/auth/register", {"email": email, "password": "password123"}))

for i in range(rounds):
    pid = random.randint(1, 6)
    method, path, body = random.choice([
        ("GET", "/api/products", None),
        ("GET", "/api/products?q=book", None),
        ("GET", f"/api/products/{pid}", None),
        ("GET", "/api/products/999", None),                       # 404
        ("GET", "/api/products/abc", None),                       # 422
        ("POST", "/api/cart/items", {"product_id": pid, "quantity": 1}),
        ("GET", "/api/cart", None),
        ("POST", "/api/auth/login", {"email": email, "password": "wrongpassword"}),   # 401
    ])
    print(i + 1, method, path, "->", call(method, path, body))
    time.sleep(0.2)