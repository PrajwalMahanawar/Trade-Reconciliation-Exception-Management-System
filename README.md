# Trade Reconciliation & Exception Management System

A full-stack reconciliation system for comparing Front Office trade files against Custodian files, validating trade quality, classifying exceptions, and producing operational dashboards and reports.

![Dashboard desktop output](docs/images/dashboard-desktop.png)

## Stack

- Backend: Python, Django REST Framework, Pandas, OpenPyXL
- Database: PostgreSQL via `DATABASE_URL`, SQLite fallback for local development
- Frontend: React / Next.js
- Analytics: ORM queries, Pandas report exports, SQL examples

## What The System Produces

The demo data produces the same operations workflow described in the brief:

| Trade | Result |
| --- | --- |
| `1001` | Matched in Internal and Custodian |
| `1002` | Quantity Difference: Internal `200`, Custodian `180` |
| `1003` | Missing Custodian Trade |
| `1004` | Missing Internal Trade |

Dashboard summary from the seeded run:

| Metric | Output |
| --- | ---: |
| Total Trades | `6` |
| Matched % | `33.33%` |
| Open Exceptions | `3` |
| Resolved Exceptions | `0` |
| Failed Trades | `0` |
| Trade Volume | `700` |

Full output documentation, including screenshots, API responses, reconciliation tables, report formats, and diagrams, is available in [docs/OUTPUTS.md](docs/OUTPUTS.md).

## Architecture

```mermaid
flowchart TD
    A["Trade Files (CSV)"] --> B["Data Import Service"]
    B --> C["PostgreSQL / SQLite Database"]
    C --> D["Validation Engine"]
    D --> E["Reconciliation Engine"]
    E --> F["Exception Detection"]
    F --> G["Dashboard + Reports"]
    F --> H["Audit Trail"]
```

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

## Demo Data

Sample files are included:

- [sample_data/internal_trades.csv](sample_data/internal_trades.csv)
- [sample_data/custodian_trades.csv](sample_data/custodian_trades.csv)

Seed and run the demo:

```bash
cd backend
python3 manage.py migrate
python3 manage.py seed_demo
python3 manage.py runserver 8000
```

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

Example dashboard response:

```json
{
  "total_trades": 6,
  "matched_percent": 33.33,
  "open_exceptions": 3,
  "resolved_exceptions": 0,
  "failed_trades": 0,
  "trade_volume": 700.0,
  "exception_categories": [
    { "exception_type": "Missing Trade", "count": 2 },
    { "exception_type": "Quantity Difference", "count": 1 }
  ],
  "daily_trend": [
    { "day": "2026-06-27", "status": "EXCEPTION", "count": 4 },
    { "day": "2026-06-27", "status": "MATCHED", "count": 2 }
  ]
}
```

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

## Visual Outputs

Desktop dashboard:

![Dashboard desktop output](docs/images/dashboard-desktop.png)

Mobile dashboard:

![Dashboard mobile output](docs/images/dashboard-mobile.png)

## Verification

Commands used to verify the implementation:

```bash
cd backend
python3 manage.py check
python3 manage.py migrate
python3 manage.py test

cd ../frontend
npm run build
```
