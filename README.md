# Trade Reconciliation & Exception Management System

A full-stack reconciliation system for comparing Front Office trade files against Custodian files, validating trade quality, classifying exceptions, and producing operational dashboards and reports.

## Stack

- Backend: Python, Django REST Framework, Pandas, OpenPyXL
- Database: PostgreSQL via `DATABASE_URL`, SQLite fallback for local development
- Frontend: React / Next.js
- Analytics: ORM queries, Pandas report exports, SQL examples

## Quick Start

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.

## PostgreSQL

Set `DATABASE_URL` before running migrations:

```bash
export DATABASE_URL=postgres://user:password@localhost:5432/trade_recon
```

## API Highlights

- `POST /api/imports/` upload internal and custodian CSV files
- `POST /api/reconciliations/run/` run reconciliation for the latest import batch
- `GET /api/trades/?search=1001` search by trade ID, ISIN, portfolio, counterparty
- `GET /api/exceptions/` list exceptions
- `GET /api/dashboard/summary/` dashboard metrics
- `GET /api/reports/daily/?format=xlsx` export daily report

## CSV Columns

Required headers:

```csv
trade_id,portfolio,isin,security_name,quantity,price,trade_date,settlement_date,currency,counterparty
```

`trade_date` and `settlement_date` should use `YYYY-MM-DD`.

## Example Outcome

Given the sample data from the project brief:

- Trade `1001`: Matched
- Trade `1002`: Quantity Difference
- Trade `1003`: Missing Custodian Trade
- Trade `1004`: Missing Internal Trade

