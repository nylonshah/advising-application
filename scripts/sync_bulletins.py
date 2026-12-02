"""Discover bulletin editions or stage explicit source pages for review.

Run from the repository root. Downloads never publish executable degree rules.
Use --html with a saved official page when running without network access.
"""
import argparse
import hashlib
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from advising.importers import BulletinIndexParser, allowed_iu_url

ROOT_URL = "https://bulletins.iu.edu/iub/index.html"


class IURedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed_iu_url(newurl):
            raise ValueError("Redirect left the allowlisted IU hosts.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url):
    if not allowed_iu_url(url):
        raise ValueError("Use an HTTPS page on an official IU host.")
    request = urllib.request.Request(url, headers={"User-Agent": "AcademicAdvisingPrototype/0.1 (manual academic source review)"})
    with urllib.request.build_opener(IURedirect()).open(request, timeout=30) as response:
        if "text/html" not in response.headers.get("Content-Type", ""):
            raise ValueError("Expected an HTML bulletin page.")
        raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("Page exceeds the two-megabyte staging limit.")
        return raw.decode("utf-8", errors="replace")


class PassageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = 0
        self.heading = "Source page"
        self.parts, self.blocks = [], []
        self.heading_tag = None

    def flush(self):
        text = " ".join(" ".join(self.parts).split())
        if len(text) >= 35:
            # Split within a heading boundary; overlap can be added later.
            for start in range(0, len(text), 1600):
                self.blocks.append(dict(heading=self.heading, text=text[start:start+1600], review_status="draft"))
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "nav", "header", "footer"):
            self.skip += 1
        if not self.skip and tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.flush()
            self.heading_tag = tag
        if not self.skip and tag in ("p", "li", "br"):
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag in ("script", "style", "nav", "header", "footer"):
            self.skip = max(0, self.skip-1)
        if self.skip:
            return
        if tag == self.heading_tag:
            self.heading = " ".join(" ".join(self.parts).split())
            self.heading_tag, self.parts = None, []
        if tag in ("p", "ul", "ol", "section"):
            self.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["discover", "stage"])
    parser.add_argument("--url", default=ROOT_URL)
    parser.add_argument("--html", type=Path)
    parser.add_argument("--year")
    parser.add_argument("--school")
    parser.add_argument("--program-id")
    parser.add_argument("--output", type=Path, default=Path("data/staging"))
    args = parser.parse_args()
    if not allowed_iu_url(args.url):
        parser.error("Use an official IU HTTPS URL.")
    if args.command == "stage" and not all([args.year, args.school, args.program_id]):
        parser.error("Staged pages require --year, --school, and --program-id.")
    html = args.html.read_text() if args.html else download(args.url)
    args.output.mkdir(parents=True, exist_ok=True)
    if args.command == "discover":
        index = BulletinIndexParser(args.url)
        index.feed(html)
        if not index.entries:
            raise ValueError("No school/year links found. Inspect markup before replacing the directory.")
        result = dict(root_url=args.url, checked_at=datetime.now(timezone.utc).isoformat(), editions=index.entries)
        target = args.output / "bulletin-directory.json"
    else:
        digest = hashlib.sha256(html.encode()).hexdigest()
        passages = PassageParser()
        passages.feed(html)
        passages.flush()
        if not passages.blocks:
            raise ValueError("No readable passages found; this source needs a separate adapter.")
        result = dict(url=args.url, year=args.year, school=args.school, program_id=args.program_id, retrieved_at=datetime.now(timezone.utc).isoformat(), content_hash=digest, review_status="draft", chunks=passages.blocks)
        (args.output / (digest+".html")).write_text(html)
        target = args.output / (digest+".json")
    target.write_text(json.dumps(result, indent=2, ensure_ascii=False)+"\n")
    print("Staged for review:", target)


if __name__ == "__main__":
    main()
