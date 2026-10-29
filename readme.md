# Shopfront: Product Listing Website (Part 1)

A simple e-commerce product catalogue. Users can browse products, search and filter them, and open a details page for each product. The frontend, backend and database run together on a single computer with one command.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | HTML, CSS, vanilla JavaScript (`fetch`) |
| Backend | Python 3, FastAPI, Uvicorn |
| Database | SQLite (relational, file-based) |

## Prerequisites

- Python 3.9 or newer (`python --version`)
- pip (comes with Python)
- Git
- A modern web browser

No separate database server or Node.js is needed.

## Project structure

```
ecommerce/
├── backend/
│   ├── images/            # Product images, served at /images/...
│   ├── main.py            # FastAPI app and API endpoints
│   ├── db.py              # Database connection and initialisation script
│   ├── schema.sql         # Table definitions
│   ├── seed.sql           # Sample categories and products
│   └── requirements.txt
├── frontend/
│   ├── index.html         # Product listing page (search and filters)
│   ├── product.html       # Product details page
│   ├── app.js             # Frontend logic (calls the API)
│   └── style.css
├── screenshots/
├── .gitignore
└── README.md
```

## Setup and run

1. **Clone the repository and open the backend folder**

   ```bash
   git clone <your-repo-url>
   cd ecommerce/backend
   ```

2. **Create and activate a virtual environment**

   ```bash
   python -m venv venv

   #