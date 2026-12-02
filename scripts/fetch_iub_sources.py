"""Fetch the public IUB editions used by the invited student pilot.

Owner-operated ingestion utility; runtime application has no BeautifulSoup
dependency. Snapshots are ignored; normalized factual data is committed.
"""
import concurrent.futures
import hashlib
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/staging/iub"
YEARS = ["2024-2025", "2025-2026", "2026-2027"]
GENED_ROOT = "https://apps.ovpue.indiana.edu/gened-search/"
KELLEY_ROOT = "https://bulletin.kelley.iu.edu"


def fetch(url, data=None):
    key = hashlib.sha256((url+json.dumps(data, sort_keys=True)).encode()).hexdigest()
    CACHE.mkdir(parents=True, exist_ok=True)
    target = CACHE / (key+".html")
    if target.exists():
        return target.read_text()
    request = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data else None,
        headers={"User-Agent": "PathwayAcademicPlanning/0.2 (public academic bulletin review)"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=35) as response:
                html = response.read(8_000_000).decode("utf-8", errors="replace")
            target.write_text(html)
            return html
        except Exception:
            if attempt == 2:
                raise
            time.sleep(attempt+1)


def content(html):
    soup = BeautifulSoup(html, "html.parser")
    return soup.select_one("main") or soup.select_one("#content") or soup


def main():
    jobs, catalog = [], []
    for year in YEARS:
        url = KELLEY_ROOT+"/Undergrad/Degree/Majors?year="+year
        main = content(fetch(url))
        section = "major"
        for element in main.find_all(["h2", "a"]):
            if element.name == "h2":
                section = "co-major" if "Co-Major" in element.get_text() else "major"
            elif "/Plan/Detail?" in element.get("href", ""):
                link = urllib.parse.urljoin(url, element["href"])
                query = urllib.parse.parse_qs(urllib.parse.urlparse(link).query)
                assert query.get("year") == [year], link
                catalog.append(dict(school="Kelley", year=year, kind=section,
                    title=element.get_text(" ", strip=True), code=query["planCode"][0], url=link))
                jobs.append((link, None))
        degree_url = KELLEY_ROOT+"/Undergrad/Degree?year="+year
        for a in content(fetch(degree_url)).find_all("a", href=True):
            if "/Degree/Detail/" in a["href"]:
                link = urllib.parse.urljoin(degree_url, a["href"])
                catalog.append(dict(school="Kelley", year=year, kind="degree-core", title=a.get_text(" ", strip=True), url=link))
                jobs.append((link, None))
        base = "https://bulletins.iu.edu/iu/spea-ugrad/"+year+"/programs/bloomington/"
        for a in content(fetch(base+"index.shtml")).find_all("a", href=True):
            if "Bachelor of" in a.get_text():
                link = urllib.parse.urljoin(base, a["href"]).replace(" ", "%20")
                catalog.append(dict(school="O'Neill", year=year, kind="degree", title=a.get_text(" ", strip=True), url=link))
                jobs.append((link, None))
        term = str(4000+(int(year[:4])-2000)*10)
        jobs.append((GENED_ROOT+"fetch-result.php", dict(gened="all", keyword="", interests="", departments="", openSeatsTerm="", approvalTerm=term, limit="10000", view="list", page="1")))
        gened_url = "https://bulletins.iu.edu/iub/general-education/"+year+"/requirements/index.shtml"
        jobs.append((gened_url, None))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(fetch, url, data): (url, data) for url, data in jobs}
        for index, future in enumerate(concurrent.futures.as_completed(futures), 1):
            future.result()
            if index % 15 == 0:
                print("Fetched", index, "of", len(futures), flush=True)
    (CACHE / "manifest.json").write_text(json.dumps(catalog, indent=2)+"\n")
    print("Source editions:", len(catalog), flush=True)
    for year in YEARS:
        print(year, [(s, sum(r["year"]==year and r["school"]==s and r["kind"] in {"major", "degree"} for r in catalog)) for s in ["Kelley", "O'Neill"]], flush=True)


if __name__ == "__main__":
    main()
