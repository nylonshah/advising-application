import json
import gzip
import copy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Catalog:
    def __init__(self, path=None):
        self.data = json.loads(Path(path or ROOT / "data/catalog.json").read_text())
        if path is None:
            extra_path = ROOT / "data/iub_catalog.json"
            if extra_path.exists():
                extra = json.loads(extra_path.read_text())
                for key in ("programs", "sources", "courses"):
                    self.data[key].extend(extra[key])
                for program in extra["programs"]:
                    if program["school"] == "O'Neill":
                        for rule in program["requirements"]:
                            title = rule["title"]
                            if len(title) > 100 or "Iterative" in title or "index.html" in title:
                                if len(rule["options"]) > 1:
                                    category = "Oral communication" if "Oral Communication" in title else "Analytical courses" if "Analytical" in title else "Major elective courses"
                                    rule["title"] = category + " · choose " + str(rule["count"])
                                elif rule["options"]:
                                    rule["title"] = "Required course · " + " / ".join(c for option in rule["options"] for c in option)
                self.data["gened_approvals"] = extra["gened_approvals"]
                self.data["co_majors"] = extra["co_majors"]
                for p in extra["programs"]:
                    for r in p["requirements"]:
                        self.data["chunks"].append(dict(id=p["id"]+":"+r["id"],program_id=p["id"],source_id=r["source_id"],title=r["title"],text=r["title"]+". Options: "+"; ".join(" + ".join(o) for o in r["options"])+". "+r.get("note","")))
        self.bulletin_documents = []
        corpus_path = ROOT / 'data/bulletin_corpus.json.gz'
        if path is None and corpus_path.exists():
            corpus = json.loads(gzip.decompress(corpus_path.read_bytes()))
            self.bulletin_documents = corpus['documents']
            self.data['courses'].extend(dict(c,prerequisites=None,tags=[]) for c in corpus.get('courses',[]))
            known = {p['id'] for p in self.data['programs']}
            self.data['programs'].extend(p for p in corpus['programs'] if p['id'] not in known)
            self.data['sources'].extend({k:v for k,v in d.items() if k!='chunks'} for d in self.bulletin_documents)
        self.programs = {p["id"]: p for p in self.data["programs"]}
        self.sources = {s["id"]: s for s in self.data["sources"]}

    def program(self, program_id):
        if program_id not in self.programs:
            raise ValueError("This program/bulletin is not supported yet. Select a listed pathway.")
        return self.programs[program_id]

    def courses(self, program_id):
        year = self.program(program_id)["year"]
        return self.courses_for_year(year)

    def courses_for_year(self, year):
        result = {}
        for c in self.data["courses"]:
            if c["year"] == year:
                result.setdefault(c["code"], c)
        return result

    def public(self):
        return self.data

    def for_state(self, state):
        selected = state.get("co_major_id")
        if not selected:
            return self
        program = self.program(state["program_id"])
        co = next((p for p in self.data.get("co_majors", []) if p["id"] == selected), None)
        if not co or program.get("school") != "Kelley" or co["year"] != program["year"]:
            raise ValueError("Choose a Kelley co-major from the same bulletin year as your primary major.")
        result = copy.copy(self)
        result.programs = dict(self.programs)
        result.programs[program["id"]] = dict(program, requirements=program["requirements"]+co["requirements"], co_major=co["title"])
        return result
