import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Catalog:
    def __init__(self, path=None):
        self.data = json.loads(Path(path or ROOT / "data/catalog.json").read_text())
        self.programs = {p["id"]: p for p in self.data["programs"]}
        self.sources = {s["id"]: s for s in self.data["sources"]}

    def program(self, program_id):
        if program_id not in self.programs:
            raise ValueError("This program/bulletin is not supported yet. Select a listed pathway.")
        return self.programs[program_id]

    def courses(self, program_id):
        year = self.program(program_id)["year"]
        return {c["code"]: c for c in self.data["courses"] if c["year"] == year}

    def public(self):
        return self.data
