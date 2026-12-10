"""Structured intelligence from public SEC ownership disclosures."""

import hashlib
import re
import time
import xml.etree.ElementTree as ET

from decimal import Decimal, InvalidOperation
from urllib.request import Request, build_opener
from urllib.error import HTTPError

from .journal import FinancialEvent
from .providers import NoRedirect


MAX_XML_BYTES = 4_000_000

TRANSACTION_CODES = {
    "P": "purchase",
    "S": "sale",
    "A": "grant_or_award",
    "M": "derivative_exercise_or_conversion",
    "F": "payment_with_securities",
    "G": "gift",
    "D": "disposition_to_issuer",
    "C": "conversion",
    "X": "derivative_exercise",
}


def text(node, path):
    value = node.findtext(path)

    if value is None:
        return None

    return value.strip() or None


def decimal_value(node, path):
    value = text(node, path)

    if value is None:
        return None

    try:
        number = Decimal(value)
    except InvalidOperation:
        raise ValueError("Invalid decimal in ownership filing")

    if not number.is_finite() or number < 0:
        raise ValueError("Invalid financial quantity")

    return value


def boolean_value(value):
    if value is None:
        return None

    if value.lower() in {"1", "true"}:
        return True

    if value.lower() in {"0", "false"}:
        return False

    raise ValueError("Invalid SEC boolean field")


def filing_url(cik, accession, document):
    if not re.fullmatch(r"\d{1,10}", str(cik)):
        raise ValueError("Invalid CIK")

    if not 0 < int(cik) <= 9_999_999_999:
        raise ValueError("Invalid CIK")

    if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession):
        raise ValueError("Invalid accession number")

    # Remove the SEC presentation stylesheet directory.
    match = re.fullmatch(
        r"(?:xslF345X\d+/)?([A-Za-z0-9_.-]+\.xml)",
        document,
    )

    if match is None:
        raise ValueError("Unsupported primary document path")

    filename = match.group(1)
    compact_accession = accession.replace("-", "")

    return (
        "https://www.sec.gov/Archives/edgar/data/"
        f"{int(cik)}/{compact_accession}/{filename}"
    )


def parse_ownership_xml(raw):
    if len(raw) > MAX_XML_BYTES:
        raise ValueError("Ownership XML exceeds size limit")

    document = raw.decode("utf-8-sig")

    if re.search(
        r"<!\s*(DOCTYPE|ENTITY)",
        document,
        re.IGNORECASE,
    ):
        raise ValueError("XML declarations not permitted")

    root = ET.fromstring(document)

    if root.tag != "ownershipDocument":
        raise ValueError("Expected SEC ownership document")

    form = text(root, "documentType")

    if form not in {"4", "4/A"}:
        raise ValueError("Expected Form 4 or Form 4/A")

    issuer = {
        "cik": text(root, "issuer/issuerCik"),
        "name": text(root, "issuer/issuerName"),
        "symbol": text(root, "issuer/issuerTradingSymbol"),
    }

    if not issuer["cik"] or not issuer["cik"].isdigit():
        raise ValueError("Missing issuer identity")

    owners = []

    for owner in root.findall("reportingOwner"):
        identity = {
            "cik": text(
                owner, "reportingOwnerId/rptOwnerCik"
            ),
            "name": text(
                owner, "reportingOwnerId/rptOwnerName"
            ),
            "officer_title": text(
                owner, "reportingOwnerRelationship/officerTitle"
            ),
        }

        for role in (
            "isDirector",
            "isOfficer",
            "isTenPercentOwner",
            "isOther",
        ):
            identity[role] = boolean_value(text(
                owner,
                f"reportingOwnerRelationship/{role}",
            ))

        owners.append(identity)

    if not owners:
        raise ValueError("Missing reporting owner")

    footnotes = {
        node.attrib["id"]: "".join(node.itertext()).strip()
        for node in root.findall("footnotes/footnote")
        if "id" in node.attrib
    }

    transactions = []

    for index, tx in enumerate(root.findall(
        "nonDerivativeTable/nonDerivativeTransaction"
    )):
        code = text(
            tx, "transactionCoding/transactionCode"
        )

        direction = text(
            tx,
            "transactionAmounts/"
            "transactionAcquiredDisposedCode/value",
        )

        if not code:
            raise ValueError("Missing transaction code")

        if direction not in {"A", "D", None}:
            raise ValueError("Invalid transaction direction")

        category = TRANSACTION_CODES.get(code, "other")

        transactions.append({
            "row_index": index,
            "security": text(tx, "securityTitle/value"),
            "transaction_date": text(
                tx, "transactionDate/value"
            ),
            "code": code,
            "category": category,
            "direction": direction,
            "shares": decimal_value(
                tx,
                "transactionAmounts/"
                "transactionShares/value",
            ),
            "price": decimal_value(
                tx,
                "transactionAmounts/"
                "transactionPricePerShare/value",
            ),
            "shares_after": decimal_value(
                tx,
                "postTransactionAmounts/"
                "sharesOwnedFollowingTransaction/value",
            ),
            "ownership": text(
                tx,
                "ownershipNature/"
                "directOrIndirectOwnership/value",
            ),
            "footnote_ids": sorted({
                note.attrib["id"]
                for note in tx.iter("footnoteId")
                if "id" in note.attrib
            }),
        })

    return {
        "form": form,
        "issuer": issuer,
        "reporting_owners": owners,
        "period_of_report": text(root, "periodOfReport"),
        "rule_10b5_1_reported": boolean_value(
            text(root, "aff10b5One")
        ),
        "transactions": transactions,
        "derivative_transaction_count": len(root.findall(
            "derivativeTable/derivativeTransaction"
        )),
        "footnotes": footnotes,
        "remarks": text(root, "remarks"),
        "document_sha256": hashlib.sha256(raw).hexdigest(),
    }


def fetch_ownership_xml(url, user_agent):
    if "@" not in user_agent:
        raise ValueError("Contact email required")

    request = Request(
        url,
        headers={
            "User-Agent": user_agent,
            "Accept": "application/xml,text/xml",
        },
    )

    opener = build_opener(NoRedirect())

    try:
        with opener.open(request, timeout=20) as response:
            raw = response.read(MAX_XML_BYTES + 1)
            observed_ns = time.time_ns()

    except HTTPError as error:
        raise RuntimeError(
            f"SEC archive returned HTTP {error.code}"
        ) from None

    if len(raw) > MAX_XML_BYTES:
        raise ValueError("Ownership document too large")

    return raw, observed_ns


def enrich_filing(row, user_agent):
    metadata = row["payload"]

    cik = metadata["entity_cik"]
    accession = metadata["accessionNumber"]

    url = filing_url(
        cik, accession, metadata["primaryDocument"]
    )

    raw, observed_ns = fetch_ownership_xml(
        url, user_agent
    )

    disclosure = parse_ownership_xml(raw)

    if int(disclosure["issuer"]["cik"]) != int(cik):
        raise ValueError("Unexpected issuer identity")

    if disclosure["form"] != metadata["form"]:
        raise ValueError("Unexpected filing type")

    disclosure["accession"] = accession
    disclosure["document_url"] = url

    return FinancialEvent(
        source="sec_edgar_ownership",
        instrument=row["instrument"],
        kind="ownership_disclosure",
        source_time=row["source_time"],
        observed_ns=max(observed_ns, row["observed_ns"]),
        payload=disclosure,
    )
