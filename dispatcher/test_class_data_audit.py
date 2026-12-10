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
