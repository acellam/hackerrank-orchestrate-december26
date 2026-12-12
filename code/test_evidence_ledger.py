import unittest

from evidence_ledger import EvidenceLedger, EvidenceReference


class EvidenceLedgerTests(unittest.TestCase):
    def test_preserves_order_and_output_contract_for_sources(self):
        ledger = EvidenceLedger()
        ledger.add("delivery_01", "supports the confirmed outcome count")
        ledger.add("ab-test_01", "supports the tested creative change")
        ledger.add("ad_12", "supports the referenced opening line")

        self.assertEqual(
            ledger.references,
            (
                EvidenceReference(
                    "delivery_01", "supports the confirmed outcome count"
                ),
                EvidenceReference(
                    "ab-test_01", "supports the tested creative change"
                ),
                EvidenceReference("ad_12", "supports the referenced opening line"),
            ),
        )
        self.assertEqual(
            ledger.to_output_objects(),
            [
                {
                    "source_id": "delivery_01",
                    "detail": "supports the confirmed outcome count",
                },
                {
                    "source_id": "ab-test_01",
                    "detail": "supports the tested creative change",
                },
                {
                    "source_id": "ad_12",
                    "detail": "supports the referenced opening line",
                },
            ],
        )

    def test_deduplicates_repeated_claim_but_keeps_distinct_claims(self):
        ledger = EvidenceLedger()
        ledger.add("delivery_01", "supports the outcome count")
        ledger.add(" delivery_01 ", " supports the outcome count ")
        ledger.add("delivery_01", "supports the spend amount")

        self.assertEqual(len(ledger.references), 2)

    def test_requires_source_and_supporting_detail(self):
        ledger = EvidenceLedger()

        with self.assertRaisesRegex(ValueError, "source_id"):
            ledger.add("", "supports a claim")
        with self.assertRaisesRegex(ValueError, "evidence detail"):
            ledger.add("delivery_01", " ")


if __name__ == "__main__":
    unittest.main()
