# Financial Data and Point-in-Time Integrity

## Storage

Financial observations are stored in a local SQLite event journal.

Each record includes source, instrument, event type, provider
timestamp, local observation time, availability cutoff,
normalized payload, sequence number and SHA-256 identity.

Exact duplicate payloads are ignored without backdating
the first recorded observation.

Batch insertion is transactional.

Provider timestamps are parsed to integer nanoseconds
without floating-point conversion.

Decimal JSON numbers are retained as strings.

## Information firewall

An observation becomes eligible at the later of its reported
source timestamp and locally recorded receipt timestamp.

As-of queries exclude events whose availability cutoff exceeds
the requested decision time.

This is a conservative observed-information replay model,
not a reconstruction of actual historical public availability.

Collecting an old filing today does not make that filing
available to a simulated agent yesterday.

Source timestamps can contain provider errors.
Local receipt times depend on the system clock.

## Providers

SEC EDGAR submissions:

https://www.sec.gov/search-filings/edgar-application-programming-interfaces

Alpaca latest stock trades:

https://docs.alpaca.markets/us/reference/stocklatesttrades-1

The SEC adapter retrieves recent public filing metadata.
Form 4 transaction XML parsing is not implemented yet.

The Alpaca adapter uses authenticated IEX latest-trade snapshots.
It does not provide consolidated US market coverage, every trade,
or continuous streaming.

The application does not place brokerage orders.

## Privacy and data licensing

Credentials are supplied through environment variables
or non-echoing interactive prompts.

Credentials and databases must not be committed to Git.

Market data redistribution requires provider permission.

## Limitations

This is an application-level append-only interface,
not tamper-proof or cryptographically authenticated storage.

Exact-payload deduplication is not provider-level event
reconciliation. Corrections, deletions, and revisions
require additional semantics.

Continuous streaming, rate-controlled polling,
reconnection, stale-feed detection, completeness monitoring,
historical backfill and security identifier mapping
remain future work.
