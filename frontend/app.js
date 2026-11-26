// All data comes from the backend API. The browser never talks to the database.
const API = "/api";

const $ = (id) => document.getElementById(id);
const formatPrice = (n) =>
  "₹" + Number(n).toLocaleString("en-IN", { minimumFractionDigits: 2 });

// Product data comes from the DB, so escape it before putting it in HTML (prevents XSS).
function esc(s) {
  const d = document.createElement("div");
  d.textContent = s ?? "";
  return d.innerHTML;
}

// fetch wrapper: turns non-2xx responses into thrown errors with the server's message.
async function api(path, options = {}) {
  const opts = { credentials: "same-origin", ...options };
  if (opts.body) opts.headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  const res = await fetch(API + path, opts);
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") msg = body.detail;
      else if (Array.isArray(body.detail)) msg = body.detail.map((d) => d.msg).join(", ");
    } catch (_) {}
    const err = new Error(msg);
    err.status = res.status;
    throw err;
  }
  return res.json();
}

/* ---------- List page ---------- */

function initListPage() {
  const grid = $("grid");
  const status = $("status");
  let timer;

  async function loadCategories() {
    try {
      const cats = await api("/categories");
      $("category").insertAdjacentHTML(
        "beforeend",
        cats.map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join("")
      );
    } catch (e) {
      console.error(e);
    }
  }

  async function loadProducts() {
    const params = new URLSearchParams();
    for (const id of ["q", "category", "min_price", "max_price"]) {
      const v = $(id).value.trim();
      if (v) params.set(id, v);
    }
    status.textContent = "Loading…";
    try {
      const products = await api("/products?" + params.toString());
      status.textContent = products.length
        ? `${products.length} product${products.length === 1 ? "" : "s"}`
        : "No products match these filters. Try clearing them.";
      grid.innerHTML = products
        .map(
          (p) => `
          <a class="card" href="product.html?id=${p.id}">
            <img src="${esc(p.image_url)}" alt="${esc(p.name)}" loading="lazy">
            <div class="card-body">
              <h2>${esc(p.name)}</h2>
              <p class="desc">${esc(p.description)}</p>
              <div class="card-foot">
                <span class="price">${formatPrice(p.price)}</span>
                <span class="tag">${esc(p.category)}</span>
              </div>
            </div>
          </a>`
        )
        .join("");
    } catch (e) {
      grid.innerHTML = "";
      status.textContent = e.message; // e.g. "min_price cannot exceed max_price"
    }
  }

  // Debounce so we don't hit the API on every keystroke.
  const debounced = () => {
    clearTimeout(timer);
    timer = setTimeout(loadProducts, 300);
  };
  $("q").addEventListener("input", debounced);
  $("min_price").addEventListener("input", debounced);
  $("max_price").addEventListener("input", debounced);
  $("category").addEventListener("change", loadProducts);
  $("reset").addEventListener("click", () => {
    $("filters").reset();
    loadProducts();
  });
  $("filters").addEventListener("submit", (e) => e.preventDefault());

  loadCategories();
  loadProducts();
}

/* ---------- Detail page ---------- */

async function initDetailPage() {
  const status = $("status");
  const id = new URLSearchParams(location.search).get("id");
  if (!id) { status.textContent = "No product selected."; return; }

  status.textContent = "Loading…";
  try {
    const p = await api("/products/" + encodeURIComponent(id));
    document.title = `${p.name} — Shopfront`;
    status.textContent = "";
    const inStock = p.stock > 0;
    $("detail").innerHTML = `
      <img src="${esc(p.image_url)}" alt="${esc(p.name)}">
      <div class="detail-info">
        <span class="tag">${esc(p.category)}</span>
        <h1>${esc(p.name)}</h1>
        <p class="price big">${formatPrice(p.price)}</p>
        <p>${esc(p.description)}</p>
        <p class="muted">${inStock ? p.stock + " in stock" : "Out of stock"}</p>
        <div class="buy">
          <input type="number" id="qty" min="1" max="${p.stock}" value="1" ${inStock ? "" : "disabled"}>
          <button type="button" id="add" class="primary" ${inStock ? "" : "disabled"}>Add to cart</button>
        </div>
        <p id="buy-msg" class="status" role="status"></p>
      </div>`;

    $("add").addEventListener("click", async () => {
      const msg = $("buy-msg");
      try {
        const cart = await api("/cart/items", {
          method: "POST",
          body: JSON.stringify({ product_id: p.id, quantity: Number($("qty").value) }),
        });
        msg.innerHTML = `Added. <a href="cart.html">View cart (${cart.item_count})</a>`;
      } catch (e) {
        if (e.status === 401) {
          location.href = "auth.html?next=" + encodeURIComponent(location.pathname + location.search);
        } else {
          msg.textContent = e.message;
        }
      }
    });
  } catch (e) {
    status.textContent = e.status === 404 ? "This product doesn't exist." : e.message;
  }
}


/* Nav pages */
async function renderNav() {
  const header = document.querySelector(".site-header");
  if (!header) return;
  const nav = document.createElement("nav");
  nav.className = "nav";
  try {
    const me = await api("/auth/me");
    nav.innerHTML = `<a href="cart.html">Cart</a>
      <span class="muted">${esc(me.email)}</span>
      <button type="button" id="logout">Log out</button>`;
    header.appendChild(nav);
    $("logout").addEventListener("click", async () => {
      await api("/auth/logout", { method: "POST" });
      location.href = "/";
    });
  } catch (_) {   // a 401 here just means "not logged in"
    nav.innerHTML = `<a href="auth.html">Log in</a>`;
    header.appendChild(nav);
  }
}
document.addEventListener("DOMContentLoaded", renderNav);