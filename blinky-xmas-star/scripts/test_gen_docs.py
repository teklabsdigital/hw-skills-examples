#!/usr/bin/env python3
"""Tests of scripts/gen_docs.py: each test plants a fault and checks the generator catches it.

  1. --check passes right after the pages are written;
  2. a planted change to one written page makes --check fail and name the page;
  3. a deleted page makes --check fail;
  4. two runs give byte-identical pages;
  5. a missing input table makes the generator fail with a clear message (exit 2), not a traceback;
  6. the path guard replaces a planted private design/ path and a scratch path, and keeps a published one;
  7. --out writes only inside the given folder;
  8. a datasheets/ file that .gitignore keeps out is named "saved copy not published" in prose and listed
     under a fenced output, which stays as saved; a published file is left as it is (BR-05-05);
  9. "the user" and "the owner" read "the engineer" outside fences, not inside; the private-only
     phrases and YAGNI are replaced (BR-05-05);
 10. the Status column: exit 0 is Pass, exit 1 names the accepting decisions, an unknown exit with an
     OUTSIDE verdict is See page, and the double negative "no item is not met" is said plainly (BR-05-05).

Everything is written in the folder test_gen_docs inside the project's scratch folder (never a
system temporary folder) and removed at the start of each run. Written for this project (BR-04-26),
Python 3 standard library only. Licence: MIT (see LICENSE).

Run: python3 scripts/test_gen_docs.py
"""
import os
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GEN = os.path.join(HERE, "gen_docs.py")
SCRATCH = os.path.join(ROOT, ".hwtmp", "test_gen_docs")

sys.path.insert(0, HERE)
import gen_docs  # noqa: E402


def run(*args):
    p = subprocess.run([sys.executable, GEN] + list(args), capture_output=True, text=True, cwd=ROOT)
    return p.returncode, p.stdout + p.stderr


def tree(folder):
    out = {}
    for dp, dn, fn in os.walk(folder):
        dn.sort()
        for f in sorted(fn):
            path = os.path.join(dp, f)
            with open(path, "rb") as fh:
                out[os.path.relpath(path, folder)] = fh.read()
    return out


class GenDocs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shutil.rmtree(SCRATCH, ignore_errors=True)
        os.makedirs(SCRATCH)

    def out(self, name):
        d = os.path.join(SCRATCH, name)
        shutil.rmtree(d, ignore_errors=True)
        return d

    def test_check_passes_after_write(self):
        d = self.out("a")
        code, text = run("--out", d)
        self.assertEqual(code, 0, text)
        code, text = run("--out", d, "--check")
        self.assertEqual(code, 0, text)
        self.assertIn("pass", text)

    def test_planted_change_fails_check(self):
        d = self.out("b")
        self.assertEqual(run("--out", d)[0], 0)
        page = os.path.join(d, "calculations", "buck-design.md")
        with open(page, "a", encoding="utf-8") as f:
            f.write("a hand edit\n")
        code, text = run("--out", d, "--check")
        self.assertEqual(code, 1, text)
        self.assertIn("differs: docs/calculations/buck-design.md", text)

    def test_deleted_page_fails_check(self):
        d = self.out("c")
        self.assertEqual(run("--out", d)[0], 0)
        os.remove(os.path.join(d, "parts.md"))
        code, text = run("--out", d, "--check")
        self.assertEqual(code, 1, text)
        self.assertIn("differs: docs/parts.md", text)

    def test_two_runs_identical(self):
        d1, d2 = self.out("d1"), self.out("d2")
        self.assertEqual(run("--out", d1)[0], 0)
        self.assertEqual(run("--out", d2)[0], 0)
        t1, t2 = tree(d1), tree(d2)
        self.assertEqual(sorted(t1), sorted(t2))
        for k in t1:
            self.assertEqual(t1[k], t2[k], k)

    def test_missing_input_fails_clearly(self):
        # a copy of the repository's inputs with one table removed
        fake = self.out("root")
        shutil.copytree(os.path.join(ROOT, "design", "calcs"), os.path.join(fake, "design", "calcs"),
                        ignore=shutil.ignore_patterns("__pycache__", "wave_*.csv"))
        for f in ("parts.csv", "constraints.csv", "board-definition.csv", "stackup.csv", "fab-capabilities.csv",
                  "rails.csv", "modules.csv", "module-nets.csv", "separate-nets.csv", "floorplan.csv",
                  "pins.csv", "compliance.csv", "findings.csv"):
            shutil.copy(os.path.join(ROOT, "design", f), os.path.join(fake, "design", f))
        os.remove(os.path.join(fake, "design", "rails.csv"))
        code, text = run("--root", fake, "--out", os.path.join(fake, "docs"))
        self.assertEqual(code, 2, text)
        self.assertIn("cannot read an input", text)
        self.assertIn("rails.csv", text)
        self.assertNotIn("Traceback", text)

    def test_guard_redacts_private_paths(self):
        g = gen_docs.Guard()
        scratch = "/".join((".hwtmp", "BR-01-01", "x.py"))
        home = "/".join(("", "Users", "someone", "file"))
        text = ("see design/reports/BR-01-01.md and %s and %s, "
                "but design/parts.csv and design/calcs/buck_en.py stay" % (scratch, home))
        out = g(text, "test")
        self.assertNotIn("design/reports", out)
        self.assertNotIn(".hwtmp", out)
        self.assertNotIn(home, out)
        self.assertIn("design/parts.csv", out)
        self.assertIn("design/calcs/buck_en.py", out)
        self.assertEqual(len(g.hits), 3)

    def test_unpublished_files_marked(self):
        pats = ["datasheets/jlcpcb_*.txt", "datasheets/AP64200SP-13.pdf"]
        page = ("see datasheets/jlcpcb_x_2026.txt and AP64200SP-13.pdf p14, but datasheets/SS34.pdf and "
                "design/calcs/stackup.txt stay\n\n```text\nrecord datasheets/jlcpcb_y.txt\n```\n")
        out = gen_docs.public(page, pats)
        self.assertIn("jlcpcb_x_2026.txt" + gen_docs.NOT_PUBLISHED, out)
        self.assertIn("AP64200SP-13.pdf" + gen_docs.NOT_PUBLISHED + " p14", out)
        self.assertIn("datasheets/SS34.pdf and", out)
        self.assertIn("design/calcs/stackup.txt stay", out)
        self.assertIn("```text\nrecord datasheets/jlcpcb_y.txt\n```\n", out)   # the saved output is kept
        self.assertIn("not in the repository: jlcpcb_y.txt" + gen_docs.NOT_PUBLISHED, out)
        self.assertEqual(gen_docs.unpublished_patterns(os.path.join(SCRATCH, "no-such-root")), [])

    def test_engineer_outside_fences_only(self):
        page = ("The user's cable; the owner agreed; YAGNI; price; the user request is in [private record] "
                "section 9; class 2; not yet seen by the user\n\n```text\nthe user must ensure\n```\n")
        out = gen_docs.public(page, [])
        self.assertIn("The engineer's cable; the engineer agreed; add nothing that is not needed; price; class 2",
                      out)
        self.assertNotIn("[private record] section", out)
        self.assertNotIn("not yet seen", out)
        self.assertIn("```text\nthe user must ensure\n```", out)

    def test_status_column(self):
        self.assertEqual(gen_docs.status("led_data", "check: all inside\n(exit 0)", "0"), "Pass")
        self.assertEqual(gen_docs.status("buck_en", "result: OUTSIDE: x\n(exit 1)", "1"),
                         "Accepted exception (DC-145, DC-146)")
        self.assertEqual(gen_docs.status("other", "result: OUTSIDE: x", "not recorded"), "See page")
        self.assertEqual(gen_docs.status("other", "result: OUTSIDE: x\n(exit 1)", "1"), "See page")
        self.assertEqual(gen_docs.status("buck-design", "result: no item is not met", "not recorded"), "Pass")
        self.assertEqual(gen_docs.verdict_lines("result: no item is not met"), ["result: every item is met"])
        self.assertTrue(gen_docs.status("emissions", "x\n(exit 0)", "0").startswith("Estimate only"))

    def test_out_writes_only_there(self):
        d = self.out("e")
        before = os.path.getmtime(os.path.join(ROOT, "docs", "calculations.md"))
        self.assertEqual(run("--out", d)[0], 0)
        self.assertTrue(os.path.exists(os.path.join(d, "calculations.md")))
        self.assertEqual(before, os.path.getmtime(os.path.join(ROOT, "docs", "calculations.md")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
