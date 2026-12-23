"""Rules every entry of the list must keep. Run: python3 -m unittest discover -s tests -v"""
import csv
import datetime
import json
import os
import re
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KINDS = {"portal", "dataset", "statistics", "api", "map", "law", "docs", "tool", "package", "list"}
ACCESS = {"nothing", "free account", "UAE PASS", "free API key", "request form", "mixed"}
SCRIPT = {"yes", "partly", "no"}
LANGS = {"en", "ar"}
# Words a neutral list does not need. Checked in descriptions only, as whole words.
PUFF = ("best", "leading", "ultimate", "amazing", "awesome", "powerful", "comprehensive", "cutting-edge",
        "world-class", "unique", "revolutionary", "seamless", "robust", "premier", "state-of-the-art", "easy",
        "simply", "largest", "biggest", "fastest", "most")
LINE = re.compile(r"^- \[[^\]]+\]\(https://[^)\s]+\) - [A-Z0-9].*\.$")


def load(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


def key(name):
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


class Entries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = load("entries.json")
        cls.sections = load("sections.json")

    def each(self):
        for e in self.entries:
            with self.subTest(entry=e.get("name")):
                yield e

    def test_fields(self):
        need = {"name", "url", "section", "publisher", "kind", "description", "licence", "licence_url", "formats",
                "access", "script", "script_note", "languages", "checked", "ours"}
        for e in self.each():
            self.assertEqual(need - set(e), set())
            self.assertIn(e["kind"], KINDS)
            self.assertIn(e["access"], ACCESS)
            self.assertIn(e["script"], SCRIPT)
            self.assertTrue(e["languages"] and set(e["languages"]) <= LANGS)
            self.assertIsInstance(e["formats"], list)
            self.assertIsInstance(e["ours"], bool)
            self.assertTrue(e["publisher"].strip())
            self.assertTrue(e["licence"].strip(), "say 'no reuse terms stated' when there are none")
            self.assertTrue(e["script_note"].strip())

    def test_addresses(self):
        for e in self.each():
            self.assertTrue(e["url"].startswith("https://"), e["url"])
            self.assertNotIn(" ", e["url"])
            if e["licence_url"]:
                self.assertTrue(e["licence_url"].startswith("https://"), e["licence_url"])

    def test_no_duplicates(self):
        urls = [e["url"].rstrip("/").lower() for e in self.entries]
        names = [key(e["name"]) for e in self.entries]
        self.assertEqual(sorted(set(urls)), sorted(urls))
        self.assertEqual(sorted(set(names)), sorted(names))

    def test_description(self):
        for e in self.each():
            d = e["description"]
            self.assertTrue(d[0].isupper() or d[0].isdigit(), d)
            self.assertTrue(d.endswith("."), d)
            self.assertLessEqual(len(d), 260, "keep the description to two short sentences")
            self.assertNotIn("  ", d)
            self.assertNotIn("\u2014", d)
            words = set(re.findall(r"[a-z-]+", d.lower()))
            self.assertEqual(words & set(PUFF), set(), d)

    def test_checked_date(self):
        today = datetime.date.today()
        for e in self.each():
            day = datetime.date(*[int(p) for p in e["checked"].split("-")])
            self.assertLessEqual(day, today)

    def test_sections_exist_and_are_used(self):
        titles = [s["title"] for s in self.sections]
        self.assertEqual(len(titles), len(set(titles)))
        used = set(e["section"] for e in self.entries)
        self.assertEqual(used - set(titles), set())
        self.assertEqual(set(titles) - used, set(), "a section with no entries")

    def test_ours_are_marked(self):
        for e in self.each():
            is_taza = "github.com/taza-ae/" in e["url"] or "taza.ae" in e["url"].split("/")[2]
            self.assertEqual(e["ours"], is_taza, "ours must be true for Taza's own work, and only for it")
            if e["section"] == "By Taza":
                self.assertTrue(e["ours"])

    def test_own_work_is_a_minority(self):
        ours = sum(1 for e in self.entries if e["ours"])
        self.assertLess(ours * 4, len(self.entries), "the list is about the subject, not about its maintainer")


class Readme(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            cls.text = f.read()
        cls.entries = load("entries.json")

    def test_generated_files_are_current(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "build.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_every_entry_is_in_the_readme_once(self):
        for e in self.entries:
            self.assertEqual(self.text.count("](%s)" % e["url"]) >= 1, True, e["url"])
            self.assertEqual(self.text.count("- [%s](%s)" % (e["name"], e["url"])), 1, e["name"])

    def test_entry_lines(self):
        body = self.text.split("## Contents", 1)[1]
        for ln in body.splitlines():
            if ln.startswith("- [") and "](#" not in ln:
                self.assertRegex(ln, LINE)

    def test_alphabetical_inside_sections(self):
        section, names = None, []
        for ln in self.text.splitlines() + ["## end"]:
            if ln.startswith("## "):
                if names:
                    self.assertEqual(names, sorted(names), section)
                section, names = ln[3:], []
            elif ln.startswith("- [") and "](#" not in ln:
                names.append(key(ln[3:ln.index("]")]))

    def test_contents_match_headings(self):
        heads = [ln[3:] for ln in self.text.splitlines() if ln.startswith("## ")]
        toc = re.findall(r"^- \[([^\]]+)\]\(#", self.text, flags=re.M)
        for t in toc:
            self.assertIn(t, heads)

    def test_table_matches(self):
        with open(os.path.join(ROOT, "sources.csv"), encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), len(self.entries))
        self.assertEqual(sorted(r["url"] for r in rows), sorted(e["url"] for e in self.entries))


if __name__ == "__main__":
    unittest.main()
