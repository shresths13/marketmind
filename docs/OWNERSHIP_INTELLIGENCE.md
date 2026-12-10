# SEC Ownership Intelligence

MarketMind enriches recorded Form 4 metadata with the original
public ownership XML documents.

## Normalization

Preserve the issuer CIK, reporting owners, accession number,
transaction code, transaction date, decimal shares and price,
post-transaction holdings, ownership form and footnotes.

Preserve Form 4/A amendments as separate disclosures.

Keep transactions at filing-row granularity. Joint filings
must not multiply transaction volume by the number of owners.

Missing numeric values remain missing rather than becoming zero.

## Interpretation

Transaction codes distinguish purchases, sales, grants,
gifts, tax-related dispositions and derivative activity.

A reported Rule 10b5-1 indicator is retained at filing level.
An absent indicator is unknown, not evidence of no trading plan.

Code P includes open-market and private purchases.
Code S includes open-market and private sales.

These codes alone do not establish investment intent.

## Temporal integrity

Enriched transaction details become available no earlier
than the recorded XML retrieval time.

The transaction date must never be substituted for public
information availability.

## Safety and provenance

Use HTTPS SEC archive URLs with validated path components.
Reject oversized documents and XML entity declarations.

Retain the original document URL and SHA-256 digest.

The collector performs sequential requests with a minimum
half-second delay between successful document requests.

## Limitations

Non-derivative transaction rows are normalized.
Derivative transaction rows are counted but not normalized.

Footnotes are preserved without automated interpretation.
Amendment reconciliation and underlying economic exposure
are not yet implemented.

The journal cannot establish historical information availability
before the actual collection date.

The original raw XML bytes are not retained by this module.
No findings of illegal trading are inferred from disclosures.

Reference:
https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data
