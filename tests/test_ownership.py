import unittest

from unittest.mock import patch

from marketmind.data.ownership import (
    filing_url,
    parse_ownership_xml,
    enrich_filing,
)

from marketmind.data.journal import (
    EventJournal,
    timestamp_ns,
)


XML = b"""
<ownershipDocument>
  <documentType>4</documentType>
  <periodOfReport>2025-01-02</periodOfReport>
  <aff10b5One>1</aff10b5One>
  <issuer>
    <issuerCik>0000320193</issuerCik>
    <issuerName>Example Issuer</issuerName>
    <issuerTradingSymbol>AAPL</issuerTradingSymbol>
  </issuer>
  <reportingOwner>
    <reportingOwnerId>
      <rptOwnerCik>0000000001</rptOwnerCik>
      <rptOwnerName>Example Owner</rptOwnerName>
    </reportingOwnerId>
    <reportingOwnerRelationship>
      <isOfficer>1</isOfficer>
      <isDirector>0</isDirector>
      <officerTitle>Example Officer</officerTitle>
    </reportingOwnerRelationship>
  </reportingOwner>
  <nonDerivativeTable>
    <nonDerivativeTransaction>
      <securityTitle>
        <value>Common Stock</value>
      </securityTitle>
      <transactionDate>
        <value>2025-01-02</value>
      </transactionDate>
      <transactionCoding>
        <transactionCode>S</transactionCode>
      </transactionCoding>
      <transactionAmounts>
        <transactionShares>
          <value>100.5</value>
        </transactionShares>
        <transactionPricePerShare>
          <value>185.1234</value>
          <footnoteId id="F1"/>
        </transactionPricePerShare>
        <transactionAcquiredDisposedCode>
          <value>D</value>
        </transactionAcquiredDisposedCode>
      </transactionAmounts>
      <postTransactionAmounts>
        <sharesOwnedFollowingTransaction>
          <value>900.5</value>
        </sharesOwnedFollowingTransaction>
      </postTransactionAmounts>
      <ownershipNature>
        <directOrIndirectOwnership>
          <value>D</value>
        </directOrIndirectOwnership>
      </ownershipNature>
    </nonDerivativeTransaction>
  </nonDerivativeTable>
  <derivativeTable>
    <derivativeTransaction/>
  </derivativeTable>
  <footnotes>
    <footnote id="F1">Example weighted average.</footnote>
  </footnotes>
</ownershipDocument>
"""


class OwnershipTests(unittest.TestCase):
    def test_normalization(self):
        result = parse_ownership_xml(XML)
        tx = result["transactions"][0]

        self.assertEqual(tx["category"], "sale")
        self.assertEqual(tx["shares"], "100.5")
        self.assertEqual(tx["price"], "185.1234")
        self.assertEqual(tx["shares_after"], "900.5")
        self.assertEqual(tx["direction"], "D")
        self.assertEqual(tx["footnote_ids"], ["F1"])
        self.assertTrue(result["rule_10b5_1_reported"])
        self.assertEqual(result["derivative_transaction_count"], 1)

        self.assertTrue(
            result["reporting_owners"][0]["isOfficer"]
        )

    def test_grant_is_not_purchase(self):
        result = parse_ownership_xml(
            XML.replace(
                b"<transactionCode>S",
                b"<transactionCode>A",
            )
        )

        self.assertEqual(
            result["transactions"][0]["category"],
            "grant_or_award",
        )

    def test_unknown_plan_is_not_false(self):
        result = parse_ownership_xml(
            XML.replace(
                b"<aff10b5One>1</aff10b5One>",
                b"",
            )
        )

        self.assertIsNone(result["rule_10b5_1_reported"])

    def test_invalid_xml(self):
        with self.assertRaises(ValueError):
            parse_ownership_xml(
                b'<!DOCTYPE root><root/>'
            )

        with self.assertRaises(ValueError):
            parse_ownership_xml(
                XML.replace(b"185.1234", b"NaN")
            )

        with self.assertRaises(ValueError):
            parse_ownership_xml(b"<html/>")

    def test_archive_url(self):
        self.assertEqual(
            filing_url(
                "0000320193",
                "0000320193-25-000001",
                "xslF345X06/form4.xml",
            ),
            "https://www.sec.gov/Archives/edgar/data/"
            "320193/000032019325000001/form4.xml",
        )

        for document in (
            "../form4.xml",
            "https://example.com/form4.xml",
            "form4.html",
        ):
            with self.assertRaises(ValueError):
                filing_url(
                    "320193",
                    "0000320193-25-000001",
                    document,
                )

    @patch("marketmind.data.ownership.fetch_ownership_xml")
    def test_temporal_integrity(self, fetch):
        timestamp = "2025-01-03T14:00:00Z"
        ns = timestamp_ns(timestamp)

        fetch.return_value = XML, ns + 1000

        metadata = {
            "instrument": "CIK:0000320193",
            "source_time": timestamp,
            "observed_ns": ns + 100,
            "payload": {
                "entity_cik": "0000320193",
                "accessionNumber": "0000320193-25-000001",
                "primaryDocument": "xslF345X06/form4.xml",
                "form": "4",
            },
        }

        event = enrich_filing(
            metadata, "Research contact@example.com"
        )

        with EventJournal(":memory:") as journal:
            journal.append([event])

            self.assertEqual(
                journal.as_of(ns + 999), []
            )

            self.assertEqual(
                len(journal.as_of(ns + 1000)), 1
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
