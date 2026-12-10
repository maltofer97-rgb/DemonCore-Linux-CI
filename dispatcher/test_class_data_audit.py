import unittest
from class_data_audit import binding_summary,csv_ids,field,ident
class ClassDataAudit(unittest.TestCase):
    def test_signed_rank_not_positive(self):
        m=[{"class":"x","script":"spell_x","candidate_ids":[123],"related_ids":[456]}]
        rows=[{"spell_id":-123,"script":"spell_x"},{"spell_id":123,"script":"spell_other"},{"spell_id":456,"script":"spell_x"}]
        r=binding_summary(m,rows)[0]
        self.assertEqual(r["exact_positive"],[])
        self.assertEqual(r["negative_rank_candidates"],rows[:1])
        self.assertEqual(r["other_name_bindings"],rows[1:2])
        self.assertEqual(r["other_ids_for_script"],rows[2:])
    def test_id_validation(self):
        self.assertEqual(csv_ids([2,1,2]),"1,2")
        for bad in ([],[0],[-1],[True],["1"],[2147483648]):
            with self.assertRaises(ValueError):csv_ids(bad)
    def test_schema_identifiers(self):
        self.assertEqual(field(["SpellID"],"spellid"),"SpellID")
        self.assertIsNone(field(["ID"],"spellid"))
        self.assertEqual(ident("spell_id"),chr(96)+"spell_id"+chr(96))
        with self.assertRaises(ValueError):ident("bad;DROP")

    def test_reviewed_sql_blob(self):
        import hashlib
        from class_data_audit import reviewed_sql
        raw=b"SELECT 1;"
        sha=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        self.assertEqual(reviewed_sql(raw,sha),"SELECT 1;")
        with self.assertRaises(ValueError):reviewed_sql(b"SELECT 2;",sha)

    def test_restore_rehearsal(self):
        from class_data_audit import parse_rehearsal
        self.assertEqual(parse_rehearsal("before\t0\t0\nafter_first\t1\t1\nafter_second\t1\t1\n")["after_second"],[1,1])
        for bad in ("before\t0\t0\n","before\t0\t0\nafter_first\t1\t1\nafter_second\t2\t1\n"):
            with self.assertRaises(ValueError):parse_rehearsal(bad)
