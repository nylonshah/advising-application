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


def fictional_plan(catalog,state):
    """A checked, visibly fictional fixture for public and signed-in demos."""
    import copy
    from .chat_planner import validate_proposal
    name='Fictional demo · '+state['preferences']['term']
    proposal=dict(revision=state['revision'],changes=dict(name=name,term=state['preferences']['term'],
        course_codes=['CSCI-B 365','CSCI-B 401','CSCI-B 455','CSCI-B 461'],
        explanation='Fictional demonstration only: data mining, computing theory, machine learning, and databases.'))
    checked=validate_proposal(catalog.for_state(state),state,proposal,[])
    checked['plan']['synthetic']=True
    checked['plan']['warnings'].insert(0,'FICTIONAL DEMO PLAN: an illustrative course selection, not a verified enrollment schedule or degree audit.')
    return dict(id=0,name=name,snapshot=copy.deepcopy(state),result=checked['plan'],created=0)
