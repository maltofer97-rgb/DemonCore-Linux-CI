import unittest
from rehearse_azshara import insert_missing,conflict_count,verify_result,archive_rows
class RehearsalTests(unittest.TestCase):
    def test_insert_only_and_batch_guard(self):
        stmt=insert_missing("az_repair")
        self.assertIn("r.guid IS NULL AND @conflicts=0",stmt)
        self.assertIn("CREATE TEMPORARY TABLE az_seen AS SELECT guid FROM `az_repair`",stmt)
        self.assertIn("LEFT JOIN az_seen r",stmt)
        self.assertNotIn("LEFT JOIN `az_repair`",stmt)
        self.assertNotIn("DELETE",stmt)
        self.assertNotIn("REPLACE",stmt)
        self.assertNotIn("IGNORE",stmt)
        self.assertIn("r.\x60map\x60 <=> e.\x60map\x60",conflict_count("az_repair"))
    def test_bad_identifier(self):
        with self.assertRaises(ValueError):insert_missing("x;DROP")
    def test_reject_unpinned_archive(self):
        with self.assertRaises(ValueError):archive_rows(b"INSERT",{})
    def test_incomplete_report_rejected(self):
        with self.assertRaises(ValueError):verify_result("first_insert\t54\n")
