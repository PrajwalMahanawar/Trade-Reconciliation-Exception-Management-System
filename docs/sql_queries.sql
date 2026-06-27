-- Find failed trades
SELECT *
FROM reconciliation_trade
WHERE status = 'FAILED';

-- Find quantity mismatches
SELECT *
FROM reconciliation_tradeexception
WHERE exception_type = 'Quantity Difference';

-- Daily reconciliation summary
SELECT
  status,
  COUNT(*)
FROM reconciliation_trade
GROUP BY status;

-- Exception categories by open count
SELECT
  exception_type,
  COUNT(*) AS open_count
FROM reconciliation_tradeexception
WHERE status <> 'RESOLVED'
GROUP BY exception_type
ORDER BY open_count DESC;
