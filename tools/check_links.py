#!/usr/bin/env python3
"""Check every address in data/entries.json (and every other link in the README).

Many government sites in the UAE answer 403 to anything that is not a browser, or do not answer servers abroad at
all. That says nothing about whether the page still exists, so the checker sorts answers into three piles:

  ok       2xx or 3xx
  blocked  401, 403, 405, 406, 429, 5xx, timeouts and refused connections: the site is there but will not talk
           to a script from this network; a person should open it in a browser from time to time
  gone     404, 410 and host names that no longer exist: the entry has to be fixed or removed

Exit code 1 if anything is gone (or, with --strict, if an entry that is marked script-readable is blocked).

    python3 tools/check_links.py                 # whole list
    python3 tools/check_links.py --only gone     # print only what needs fixing
    python3 tools/check_links.py --report out.md # also write a Markdown report (used by the scheduled workflow)

One request a second to a site at most; an address that answers 429 is asked again after a pause. Standard library only.
"""
import argparse
import concurrent.futures
import json
import os
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) "
      "Version/17.0 Safari/605.1.15")
BLOCKED = {401, 403, 405, 406, 409, 418, 429}


def no_such_name(host):
    """True only when a public resolver says the name does not exist (NXDOMAIN). A local name server that is busy or
    refuses the question is not proof that a site is gone."""
    try:
        with urllib.request.urlopen("https://dns.google/resolve?type=A&name=" + host, timeout=15) as r:
            return json.load(r).get("Status") == 3
    except Exception:
        return False


def fetch(url, timeout=25):
    """(pile, detail) for one address. Tries twice; the second time without certificate checks, because several
    official sites serve an incomplete certificate chain that browsers repair and Python does not."""
    last = ""
    for attempt in (1, 2):
        ctx = ssl.create_default_context()
        if attempt == 2:
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*;q=0.8",
                                                   "Accept-Language": "en"})
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                r.read(2048)
                return "ok", str(r.status) + (" (certificate chain incomplete)" if attempt == 2 else "")
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return "gone", str(e.code)
            if e.code in BLOCKED or e.code >= 500:
                return "blocked", str(e.code)
            return "blocked", str(e.code)
        except urllib.error.URLError as e:
            reason = e.reason
            if isinstance(reason, socket.gaierror):
                if no_such_name(urllib.parse.urlsplit(url).hostname):
                    return "gone", "host name does not exist"
                last = "name lookup failed here"
                continue
            last = type(reason).__name__ if not isinstance(reason, str) else reason
            if isinstance(reason, ssl.SSLError) and attempt == 1:
                continue
            if attempt == 1:
                continue
        except (socket.timeout, TimeoutError):
            last = "timeout"
        except (ConnectionError, ssl.SSLError, OSError) as e:
            last = type(e).__name__
        except Exception as e:  # anything odd in a header or redirect: report, do not crash the run
            last = type(e).__name__
    return "blocked", last or "no answer"


def fetch_site(urls, pause=1.0, wait=30):
    """The addresses of one site, one after another."""
    out = {}
    for i, url in enumerate(urls):
        if i:
            time.sleep(pause)
        out[url] = fetch(url)
        for attempt in (1, 2):
            if out[url][1] != "429":
                break
            time.sleep(wait * attempt)
            out[url] = fetch(url)
    return out


def by_site(urls):
    sites = {}
    for u in urls:
        sites.setdefault(urllib.parse.urlsplit(u).netloc, []).append(u)
    return list(sites.values())


def readme_links():
    path = os.path.join(ROOT, "README.md")
    if not os.path.exists(path):
        return []
    text = open(path, encoding="utf-8").read()
    return sorted(set(m.rstrip(".,") for m in re.findall(r"\]\((https?://[^)\s]+)\)", text)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["ok", "blocked", "gone"])
    ap.add_argument("--strict", action="store_true", help="also fail when a script-readable entry is blocked")
    ap.add_argument("--report")
    ap.add_argument("--workers", type=int, default=24, help="sites at a time; a site gets one request a second")
    a = ap.parse_args()

    entries = json.load(open(os.path.join(ROOT, "data", "entries.json"), encoding="utf-8"))
    wanted = {}
    for e in entries:
        wanted.setdefault(e["url"], []).append(e)
        if e.get("licence_url"):
            wanted.setdefault(e["licence_url"], [])
    for u in readme_links():
        wanted.setdefault(u, [])

    urls = sorted(wanted)
    with concurrent.futures.ThreadPoolExecutor(a.workers) as pool:
        results = {}
        for part in pool.map(fetch_site, by_site(urls)):
            results.update(part)
    piles = {"ok": [], "blocked": [], "gone": []}
    for u in urls:
        piles[results[u][0]].append(u)
    strict_fail = [u for u in piles["blocked"] if any(e.get("script") == "yes" for e in wanted[u])]

    for pile in ("gone", "blocked", "ok"):
        if a.only and a.only != pile:
            continue
        for u in piles[pile]:
            names = ", ".join(e["name"] for e in wanted[u]) or "(link in text)"
            print("%-8s %-28s %s  [%s]" % (pile, results[u][1][:28], u, names))
    print("\n%d addresses: %d ok, %d blocked to this script, %d gone" %
          (len(urls), len(piles["ok"]), len(piles["blocked"]), len(piles["gone"])))

    if a.report:
        with open(a.report, "w", encoding="utf-8") as f:
            f.write("%d addresses checked: %d ok, %d blocked to the checker, %d gone.\n\n" %
                    (len(urls), len(piles["ok"]), len(piles["blocked"]), len(piles["gone"])))
            if piles["gone"]:
                f.write("## Gone: fix or remove\n\n")
                for u in piles["gone"]:
                    f.write("- %s (%s): %s\n" % (u, results[u][1],
                                                 ", ".join(e["name"] for e in wanted[u]) or "link in text"))
            if strict_fail:
                f.write("\n## Marked script-readable, but blocked from here\n\n")
                for u in strict_fail:
                    f.write("- %s (%s)\n" % (u, results[u][1]))
            f.write("\nSites that block scripts or servers abroad are not listed: open them in a browser.\n")

    bad = bool(piles["gone"]) or (a.strict and bool(strict_fail))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
