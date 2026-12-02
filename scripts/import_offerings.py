"""Import a manually normalized, reviewed offering CSV, not live seat counts.

Input columns: code,status (listed or not_listed). Source URL is mandatory.
The importer replaces only the selected term, preserving other terms.
"""
import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from advising.engine import normalize_code
from advising.importers import allowed_iu_url


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--term", required=True)
    parser.add_argument("--source-url", required=True)
    parser.add_argument("--output", type=Path, default=Path("data/offerings.json"))
    args = parser.parse_args()
    if not allowed_iu_url(args.source_url):
        parser.error("Use the official IU schedule URL.")
    import re
    if not re.fullmatch(r"(Spring|Summer|Fall) 20\d{2}", args.term):
        parser.error("Use a term such as Spring 2027.")
    entries, seen = [], set()
    with args.csv_path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            code = normalize_code(row["code"])
            status = row["status"].strip()
            if status not in {"listed", "not_listed"} or code in seen:
                raise ValueError("Each course needs one explicit listed/not_listed status.")
            seen.add(code)
            entries.append(dict(code=code, campus="Bloomington", term=args.term, status=status, source_url=args.source_url, checked_at=datetime.now(timezone.utc).isoformat()))
    if not entries:
        raise ValueError("No course offerings found; existing data was not changed.")
    existing = json.loads(args.output.read_text()) if args.output.exists() else []
    merged = [r for r in existing if r["term"] != args.term] + entries
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(".tmp")
    temporary.write_text(json.dumps(merged, indent=2)+"\n")
    temporary.replace(args.output)
    print("Imported {} offering records for {}".format(len(entries), args.term))


if __name__ == "__main__":
    main()
