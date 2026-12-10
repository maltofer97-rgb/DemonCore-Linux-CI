# SPDX-License-Identifier: GPL-3.0-or-later
import pathlib
import subprocess
import tempfile
import unittest
import chronicles_xp_guard as guard

FIXTURE = pathlib.Path(__file__).resolve().parents[1] / "ports/chronicles/BaseGain.fixture.h"
PRELUDE = r"""
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdlib>
using uint8 = std::uint8_t;
using uint32 = std::uint32_t;
using std::round;
struct GtXpEntry { float PerKill, Divisor; };
struct Table {
    GtXpEntry row{100.f, 1.f};
    GtXpEntry const* GetRow(uint8 level) { return level > 123 || level == 0 ? nullptr : &row; }
} sXpGameTable;
uint8 GetGrayLevel(uint8) { return 1; }
uint8 GetZeroDifference(uint8) { return 10; }
struct Script { void OnBaseGainCalculation(uint32&, uint8, uint8) {} } mgr;
Script* sScriptMgr = &mgr;
"""
MAIN = r"""
int main(int argc, char**) {
    if (argc > 1) {
        assert(BaseGain(210, 110) == 0);
        assert(BaseGain(110, 210) == 0);
        assert(BaseGain(210, 210) == 0);
        assert(BaseGain(0, 110) == 0);
    } else {
        assert(BaseGain(110, 110) == 100);
        assert(BaseGain(110, 115) == 120);
        assert(BaseGain(110, 109) == 90);
        assert(BaseGain(110, 1) == 0);
    }
}
"""

class XPGuardTests(unittest.TestCase):
    def test_exact_anchor_and_no_repeat(self):
        raw = FIXTURE.read_bytes()
        patched = guard.transform(raw)
        self.assertIn(b"xpPlayer == nullptr || xpMob == nullptr", patched)
        self.assertEqual(patched.replace(guard.REPLACEMENT, guard.ANCHOR), raw)
        for invalid in (b"", raw + raw, patched):
            with self.assertRaises(ValueError):
                guard.transform(invalid)

    def test_actual_extracted_native_base_gain_with_ubsan(self):
        raw = FIXTURE.read_bytes()
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            for name, function in (("before", raw), ("after", guard.transform(raw))):
                cpp = root / (name + ".cpp")
                exe = root / name
                cpp.write_text(PRELUDE + function.decode() + MAIN)
                subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror",
                                "-fsanitize=undefined", "-fno-sanitize-recover=all",
                                str(cpp), "-o", str(exe)], check=True, timeout=30)
                subprocess.run([str(exe)], check=True, timeout=10)
                result = subprocess.run([str(exe), "missing"], capture_output=True, timeout=10)
                if name == "before":
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(b"runtime error", result.stderr)
                else:
                    self.assertEqual(result.returncode, 0, result.stderr.decode())
