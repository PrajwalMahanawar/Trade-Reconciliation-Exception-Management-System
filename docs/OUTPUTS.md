# System Outputs

This document captures the concrete output produced by the reconciliation system using the included demo CSV files.

## Visual Dashboard Output

Desktop dashboard:

![Dashboard desktop output](images/dashboard-desktop.png)

Mobile dashboard:

![Dashboard mobile output](images/dashboard-mobile.png)

## Data Flow

```mermaid
flowchart TD
    A["Internal Trades CSV"] --> C["Data Import Service"]
    B["Custodian Trades CSV"] --> C
    C --> D["Trade Validation"]
    D --> E["Trade Store"]
    E --> F["Exact Match by Trade ID"]
    F --> G["Field Comparison"]
    F --> H["Fuzzy Potential Match"]
    G --> I["Exception Classification"]
    H --> I
    I --> J["Dashboard Metrics"]
    I --> K["CSV / Excel Reports"]
    I --> L["Audit Trail"]
```

## Database View

```mermaid
erDiagram
    IMPORT_BATCH ||--o{ TRADE : contains
    IMPORT_BATCH ||--o{ RECONCILIATION_RUN : reconciles
    IMPORT_BATCH ||--o{ TRADE_EXCEPTION : records
    RECONCILIATION_RUN ||--o{ TRADE_EXCEPTION : creates
    TRADE ||--o{ TRADE_EXCEPTION : has
    TRADE ||--o{ AUDIT_TRAIL : audited
    TRADE_EXCEPTION ||--o{ AUDIT_TRAIL : audited

    TRADE {
        string trade_id
        string portfolio
        string isin
        decimal quantity
        decimal price
        date trade_date
        date settlement_date
        string currency
        string counterparty
        string status
    }

    TRADE_EXCEPTION {
        string exception_type
        string description
        string priority
        string status
        decimal confidence
        datetime created_at
        datetime resolved_at
    }
```

## Demo Inputs

Internal trades:

| Trade ID | ISIN | Quantity | Price | Portfolio | Counterparty |
| --- | --- | ---: | ---: | --- | --- |
| `1001` | `US0000000001` | `100` | `25.30` | Alpha | Goldman Sachs |
| `1002` | `US0000000002` | `200` | `16.10` | Alpha | Morgan Stanley |
| `1003` | `US0000000003` | `50` | `30.00` | Beta | JP Morgan |

Custodian trades:

| Trade ID | ISIN | Quantity | Price | Portfolio | Counterparty |
| --- | --- | ---: | ---: | --- | --- |
| `1001` | `US0000000001` | `100` | `25.30` | Alpha | Goldman Sachs |
| `1002` | `US0000000002` | `180` | `16.10` | Alpha | Morgan Stanley |
| `1004` | `US0000000004` | `70` | `11.20` | Gamma | Citi |

## Reconciliation Output

| Trade ID | Internal State | Custodian State | Classification |
| --- | --- | --- | --- |
| `1001` | Present, quantity `100`, price `25.30` | Present, quantity `100`, price `25.30` | Matched |
| `1002` | Present, quantity `200`, price `16.10` | Present, quantity `180`, price `16.10` | Quantity Difference |
| `1003` | Present | Missing | Missing Custodian Trade |
| `1004` | Missing | Present | Missing Internal Trade |

## Dashboard Metrics Output

| Metric | Value |
| --- | ---: |
| Total Trades | `6` |
| Matched % | `33.33%` |
| Open Exceptions | `3` |
| Resolved Exceptions | `0` |
| Failed Trades | `0` |
| Trade Volume | `700` |

Exception category output:

| Exception Category | Count |
| --- | ---: |
| Missing Trade | `2` |
| Quantity Difference | `1` |

## API Output

`GET /api/dashboard/summary/`

```json
{
  "total_trades": 6,
  "matched_percent": 33.33,
  "open_exceptions": 3,
  "resolved_exceptions": 0,
  "failed_trades": 0,
  "trade_volume": 700.0,
  "exception_categories": [
    {
      "exception_type": "Missing Trade",
      "count": 2
    },
    {
      "exception_type": "Quantity Difference",
      "count": 1
    }
  ],
  "daily_trend": [
    {
      "day": "2026-06-27",
      "status": "EXCEPTION",
      "count": 4
    },
    {
      "day": "2026-06-27",
      "status": "MATCHED",
      "count": 2
    }
  ]
}
```

`GET /api/exceptions/`

```json
{
  "count": 3,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 3,
      "trade_id": "1004",
      "exception_type": "Missing Trade",
      "description": "Missing Internal Trade for custodian trade 1004",
      "priority": "HIGH",
      "status": "OPEN",
      "confidence": null,
      "run": 1,
      "batch": 1,
      "trade": 6,
      "paired_trade": null
    },
    {
      "id": 2,
      "trade_id": "1003",
      "exception_type": "Missing Trade",
      "description": "Missing Custodian Trade for internal trade 1003",
      "priority": "HIGH",
      "status": "OPEN",
      "confidence": null,
      "run": 1,
      "batch": 1,
      "trade": 3,
      "paired_trade": null
    },
    {
      "id": 1,
      "trade_id": "1002",
      "paired_trade_id": "1002",
      "exception_type": "Quantity Difference",
      "description": "Trade 1002: Quantity differs: internal=200.0000 custodian=180.0000",
      "priority": "HIGH",
      "status": "OPEN",
      "confidence": null,
      "run": 1,
      "batch": 1,
      "trade": 2,
      "paired_trade": 5
    }
  ]
}
```

`GET /api/trades/?search=1002`

```json
{
  "count": 2,
  "results": [
    {
      "source": "CUSTODIAN",
      "trade_id": "1002",
      "isin": "US0000000002",
      "quantity": "180.0000",
      "price": "16.100000",
      "currency": "USD",
      "counterparty": "Morgan Stanley",
      "status": "EXCEPTION"
    },
    {
      "source": "INTERNAL",
      "trade_id": "1002",
      "isin": "US0000000002",
      "quantity": "200.0000",
      "price": "16.100000",
      "currency": "USD",
      "counterparty": "Morgan Stanley",
      "status": "EXCEPTION"
    }
  ]
}
```

## Report Output

The daily report endpoint exports:

- `GET /api/reports/daily/?format=csv`
- `GET /api/reports/daily/?format=xlsx`

Excel workbook sheets:

| Sheet | Contents |
| --- | --- |
| `Summary` | Trade counts grouped by status |
| `Trades` | Imported internal and custodian trades with reconciliation status |
| `Exceptions` | Exception type, description, priority, status, confidence, timestamps |

CSV export columns:

```csv
source,trade_id,portfolio,isin,quantity,price,trade_date,settlement_date,currency,counterparty,status
```

## Validation Output

The validation engine creates failed trades and validation exceptions for:

| Validation Rule | Output Classification |
| --- | --- |
| Missing Trade ID | Validation Error |
| Duplicate Trade ID | Duplicate Trade |
| Invalid ISIN | Invalid Security |
| Missing Quantity | Validation Error |
| Negative Quantity | Validation Error |
| Invalid Price | Validation Error |
| Missing Settlement Date | Validation Error |

## Advanced Matching Output

When Trade ID is missing or does not match exactly, the fuzzy matcher checks:

| Field | Weight |
| --- | ---: |
| ISIN | `35` |
| Quantity | `25` |
| Price | `25` |
| Currency | `10` |
| Counterparty similarity | `5` |

If the score is at least `95%`, the system classifies the pair as `Potential Match` and stores the confidence value on the exception.

## Verification Output

Backend test output:

```text
Creating test database for alias 'default'...
..
----------------------------------------------------------------------
Ran 2 tests in 0.026s

OK
Destroying test database for alias 'default'...
Found 2 test(s).
System check identified no issues (0 silenced).
```

Frontend build output:

```text
✓ Compiled successfully
✓ Generating static pages (4/4)

Route (app)                              Size     First Load JS
┌ ○ /                                    4.21 kB        91.5 kB
└ ○ /_not-found                          873 B          88.2 kB
```
