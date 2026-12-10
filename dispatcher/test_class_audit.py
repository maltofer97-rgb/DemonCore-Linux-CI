"""Regression tests for the conservative class-loader inventory."""
import unittest
from class_audit import loader_calls, registered_entry

class LoaderInventory(unittest.TestCase):
    def test_definition_and_real_call(self):
        calls=loader_calls("void AddSC_dh(); void AddSpellsScripts() { AddSC_dh(); }")
        self.assertEqual(registered_entry("void AddSC_dh() {}",calls,"dh"),"AddSC_dh")

    def test_declaration_is_not_call(self):
        calls=loader_calls("void AddSC_dh(); void AddSpellsScripts() {}")
        with self.assertRaises(ValueError):
            registered_entry("void AddSC_dh() {}",calls,"dh")

    def test_declaration_is_not_definition(self):
        with self.assertRaises(ValueError):
            registered_entry("void AddSC_dh();",["AddSC_dh"],"dh")

    def test_comment_and_string_are_not_definitions(self):
        for source in ('// void AddSC_dh() {}', '/* void AddSC_dh() {} */',
                       'const char* s="void AddSC_dh() {}";'):
            with self.subTest(source=source), self.assertRaises(ValueError):
                registered_entry(source,["AddSC_dh"],"dh")

    def test_comment_is_not_call(self):
        calls=loader_calls("void AddSpellsScripts() { /* AddSC_dh(); */ }")
        self.assertEqual(calls,[])

    def test_duplicate_call_rejected(self):
        calls=loader_calls("void AddSpellsScripts() { AddSC_dh(); AddSC_dh(); }")
        with self.assertRaises(ValueError):
            registered_entry("void AddSC_dh() {}",calls,"dh")

    def test_conditional_loader_fails_closed(self):
        for body in ("if (enabled) AddSC_dh();", "#if 0\nAddSC_dh();\n#endif"):
            with self.subTest(body=body), self.assertRaises(ValueError):
                loader_calls("void AddSpellsScripts() {"+body+"}")

if __name__=="__main__":
    unittest.main()
