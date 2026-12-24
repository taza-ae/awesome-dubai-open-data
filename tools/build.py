#!/usr/bin/env python3
"""Build README.md, sources.csv and sources.json from data/entries.json and data/sections.json.

    python3 tools/build.py           # write the generated files
    python3 tools/build.py --check   # fail if a generated file is out of date

The README is generated so that the list and the table can never disagree. Edit data/entries.json and the text
blocks in data/readme/, then run this. Standard library only.
"""
import csv
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "https://github.com/taza-ae/awesome-dubai-open-data"
FIELDS = ["name", "url", "section", "publisher", "kind", "description", "licence", "licence_url", "formats",
          "access", "script", "script_note", "languages", "checked", "ours"]

NOT_IN_CONTENTS = ("Related Lists", "Contributing")  # the convention of awesome lists


def load(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


def text(name):
    with open(os.path.join(ROOT, "data", "readme", name), encoding="utf-8") as f:
        return f.read().strip("\n")


def anchor(title):
    a = re.sub(r"[^a-z0-9 -]", "", title.lower())
    return a.replace(" ", "-")


def sort_key(e):
    return re.sub(r"[^a-z0-9]+", " ", e["name"].lower()).strip()


def facts(e):
    """The fixed-order sentence after the description: terms; formats; access; script."""
    parts = [e["licence"], ", ".join(e["formats"]) if e["formats"] else "web pages"]
    parts.append({"nothing": "no sign-up", "mixed": "part needs an account"}.get(e["access"], e["access"]))
    parts.append({"yes": "script-readable", "partly": "partly script-readable",
                  "no": "browser only"}[e["script"]])
    return "; ".join(parts) + "."


def line(e):
    mark = " By Taza." if e.get("ours") and e["section"] != "By Taza" else ""
    return "- [%s](%s) - %s%s %s" % (e["name"], e["url"], e["description"].strip(), mark,
                                    facts(e)[0].upper() + facts(e)[1:])


def readme(entries, sections):
    out = io.StringIO()
    w = out.write
    w(text("top.md") + "\n\n")
    w("## Contents\n\n")
    for title in re.findall(r"^## (.+)$", text("where-to-start.md") + "\n" + text("how-to-read.md"), flags=re.M):
        w("- [%s](#%s)\n" % (title, anchor(title)))
    for s in sections:
        if s["title"] not in NOT_IN_CONTENTS:
            w("- [%s](#%s)\n" % (s["title"], anchor(s["title"])))
    for title in re.findall(r"^## (.+)$", text("bottom.md"), flags=re.M):
        if title not in NOT_IN_CONTENTS:
            w("- [%s](#%s)\n" % (title, anchor(title)))
    w("\n")
    w(text("where-to-start.md") + "\n\n")
    w(text("how-to-read.md").replace("{N}", str(len(entries)))
      .replace("{CHECKED}", max(e["checked"] for e in entries)) + "\n\n")
    for s in sections:
        items = sorted((e for e in entries if e["section"] == s["title"]), key=sort_key)
        if not items:
            continue
        w("## %s\n\n" % s["title"])
        if s.get("intro"):
            w(s["intro"].strip() + "\n\n")
        for e in items:
            w(line(e) + "\n")
        w("\n")
    w(text("bottom.md") + "\n")
    return out.getvalue()


def table(entries):
    out = io.StringIO()
    wr = csv.writer(out, lineterminator="\n")
    wr.writerow(FIELDS)
    for e in entries:
        wr.writerow([("; ".join(e[k]) if isinstance(e[k], list) else ("yes" if e[k] is True else "no" if e[k] is False
                      else e[k])) for k in FIELDS])
    return out.getvalue()


def write(path, body, check):
    full = os.path.join(ROOT, path)
    old = open(full, encoding="utf-8").read() if os.path.exists(full) else None
    if old == body:
        return
    if check:
        sys.exit("build: %s is out of date: run python3 tools/build.py" % path)
    with open(full, "w", encoding="utf-8") as f:
        f.write(body)
    print("wrote", path)


def main():
    check = "--check" in sys.argv
    sections = load("sections.json")
    order = {s["title"]: i for i, s in enumerate(sections)}
    entries = load("entries.json")
    for e in entries:
        for k in FIELDS:
            if k not in e:
                sys.exit("build: %s has no %s" % (e.get("name"), k))
        if e["section"] not in order:
            sys.exit("build: %s is in unknown section %r" % (e["name"], e["section"]))
    entries = sorted(entries, key=lambda e: (order[e["section"]], sort_key(e)))
    write("README.md", readme(entries, sections), check)
    write("sources.csv", table(entries), check)
    slim = [{k: e[k] for k in FIELDS} for e in entries]
    write("sources.json", json.dumps(slim, ensure_ascii=False, indent=1) + "\n", check)
    by = {}
    for e in entries:
        by[e["section"]] = by.get(e["section"], 0) + 1
    print("ok: %d entries in %d sections" % (len(entries), len(by)))


if __name__ == "__main__":
    main()
