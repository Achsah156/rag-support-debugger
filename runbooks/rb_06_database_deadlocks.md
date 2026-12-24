# RB-06: 500/409 Database Deadlocks & Concurrent Write Locks on Bulk Syncs

## Symptoms & Error Signatures
- HTTP `500 Internal Server Error` or `409 Conflict` with DB error `deadlock detected (40P01)` or `Lock wait timeout exceeded`.
- Occurs predominantly during scheduled bulk API syncs, nightly ETL jobs, or high-concurrency updates touching the same parent row.

## Root Causes
1. **Inconsistent Lock Acquisition Order:** Transaction A locks row 1 then requests row 2, while Transaction B locks row 2 then requests row 1.
2. **Long-Running Bulk Transactions:** Updating 10,000+ rows inside a single transaction holds row/table locks for seconds, blocking concurrent API writes.
3. **Missing Foreign Key / Join Indexes:** Postgres/MySQL escalates row locks to table scans when updating or deleting unindexed child rows.

## Immediate Diagnostics
1. Query blocked sessions in PostgreSQL:
   ```sql
   SELECT pid, wait_event_type, wait_event, state, query
   FROM pg_stat_activity
   WHERE wait_event_type = 'Lock';