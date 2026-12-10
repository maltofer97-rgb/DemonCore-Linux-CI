import pathlib
import tempfile
import unittest
from db2_preflight import HEADER,inspect_header,inspect_file,preflight

class Db2PreflightTests(unittest.TestCase):
    def header(self,signature=0x31434457,layout=0x3244098B,flags=0):
        return HEADER.pack(signature,1,1,4,0,0x1234,layout,1,1,0,0,flags,-1,1,0,0,0,0,0,0,0,0)
    def test_native_header(self):
        r=inspect_header(self.header(),HEADER.size+8,"3244098B")
        self.assertEqual(r["record_count"],1)
        self.assertFalse(r["sparse"])
    def test_wrong_magic_and_layout_and_truncation(self):
        for h,size in ((self.header(signature=0x33434457),HEADER.size+8),
                       (self.header(layout=0x12345678),HEADER.size+8),
                       (self.header(),HEADER.size+7),(b"WDC1",4)):
            with self.assertRaises(ValueError):inspect_header(h,size,"3244098B")
    def test_header_does_not_certify_build(self):
        with tempfile.TemporaryDirectory() as d:
            folder=pathlib.Path(d)
            f=folder/"SpellEffect.db2"
            f.write_bytes(self.header()+bytes(8))
            self.assertEqual(len(inspect_file(f,"3244098B")["sha256"]),64)
            report=preflight(folder)
            self.assertEqual(report["files"]["SpellEffect"]["status"],"header_compatible")
            self.assertEqual(report["files"]["Spell"]["status"],"missing")
            self.assertEqual(report["build_provenance"],"UNVERIFIED")
            self.assertFalse(report["gameplay_values_admitted"])
