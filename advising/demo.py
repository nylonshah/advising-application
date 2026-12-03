"""Synthetic example only; no personal student records."""
from .storage import default_state


def example_state():
    state = default_state()
    state['profile_configured'] = True
    for code, credits in [("CSCI-C 200", 4), ("CSCI-C 212", 4), ("CSCI-C 241", 3), ("MATH-M 211", 4), ("MATH-M 212", 4), ("CSCI-Y 395", 1)]:
        state["courses"].append(dict(code=code, credits=credits, grade="A", status="completed", term="Spring 2026", origin="iu", topic=""))
    state["courses"].append(dict(code="CSCI-C 343", credits=4, grade="", status="in_progress", term="Fall 2026", origin="iu", topic=""))
    state["preferences"]["interests"] = "Machine learning, data science, finance"
    return state
