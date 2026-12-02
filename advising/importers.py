"""Explicit, reviewable course imports and safe bulletin discovery."""
import csv
import io
import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

from .engine import normalize_code, validate_history


def parse_history(text, courses):
    if not isinstance(text, str) or len(text) > 80000:
        raise ValueError("Paste at most 80,000 characters.")
    rows, warnings = [], []
    lines = [s for s in text.splitlines() if s.strip()]
    if not lines:
        raise ValueError("Paste a course list or choose a CSV first.")
    if "code" in lines[0].lower() and "," in lines[0]:
        reader = csv.DictReader(io.StringIO(text))
        for n, raw in enumerate(reader, 2):
            raw = {str(k).strip().lower(): v for k, v in raw.items() if k is not None}
            try:
                rows.extend(validate_history([raw]))
            except ValueError as exc:
                warnings.append("Row {}: {}".format(n, exc))
    else:
        for n, line in enumerate(lines, 1):
            match = re.search(r"\b([A-Za-z]{2,8})[\s-]*([A-Za-z])[\s-]*(\d{3})\b", line)
            if not match:
                warnings.append("Line {} was not imported: no complete course code.".format(n))
                continue
            code = normalize_code("{}-{} {}".format(*match.groups()))
            tail = line[match.end():].strip(" ,|\t")
            parts = [p.strip() for p in re.split(r"[,|\t]", tail)]
            grade = parts[0].upper() if parts else ""
            known_grades = {"A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "D-", "F", "P", "W", "I", "NR", "S", "IP", ""}
            if grade not in known_grades:
                # Never infer a grade from prose or silently assume a pass.
                grade = ""
                warnings.append("Line {}: grade not recognized; confirm it in the table.".format(n))
            status = "in_progress" if grade == "IP" else "withdrawn" if grade == "W" else "failed" if grade == "F" else "completed"
            row = dict(code=code, grade="" if grade == "IP" else grade, credits=courses.get(code, {}).get("credits"), status=status, term=parts[2] if len(parts)>2 else "", origin="iu")
            if len(parts)>1 and parts[1]:
                try:
                    row["credits"] = float(parts[1])
                except ValueError:
                    warnings.append("Line {}: credits need confirmation.".format(n))
            try:
                rows.extend(validate_history([row]))
            except ValueError as exc:
                warnings.append("Line {}: {}".format(n, exc))
    if len(rows) > 300:
        raise ValueError("Import at most 300 courses at a time.")
    missing = sum(r["status"] == "completed" and r["origin"] == "iu" and r["grade"] in {"", "I", "NR"} for r in rows)
    if missing:
        warnings.insert(0, "{} completed course{} lack final grades. You may save the list, but must add actual grades or correct course statuses before generating a plan. No grades have been assumed.".format(missing, "s" if missing != 1 else ""))
    return dict(courses=rows, warnings=warnings, requires_confirmation=True)


def allowed_iu_url(url):
    p = urlparse(url)
    return p.scheme == "https" and p.port in (None, 443) and not p.username and not p.password and bool(p.hostname) and (p.hostname.endswith(".iu.edu") or p.hostname.endswith(".indiana.edu"))


class BulletinIndexParser(HTMLParser):
    """Read school/year links, including schools hosted on other IU domains."""
    def __init__(self, root_url):
        super().__init__()
        self.root_url, self.school, self.entries = root_url, "", []
        self.heading, self.anchor, self.text = None, None, []

    def handle_starttag(self, tag, attrs):
        if tag in ("h2", "h3"):
            self.heading, self.text = tag, []
        if tag == "a":
            self.anchor, self.text = dict(attrs).get("href"), []

    def handle_data(self, data):
        if self.heading or self.anchor:
            self.text.append(data)

    def handle_endtag(self, tag):
        text = " ".join("".join(self.text).split())
        if tag == self.heading:
            self.school, self.heading = text, None
        if tag == "a" and self.anchor:
            url = urljoin(self.root_url, self.anchor)
            if re.fullmatch(r"20\d\d[-–]20\d\d", text) and allowed_iu_url(url):
                self.entries.append(dict(school=self.school, year=text.replace("–", "-"), url=url))
            self.anchor = None
