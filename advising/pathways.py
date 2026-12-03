"""Declarative school progress and conservative draft planning for the pilot."""
import copy
import re


def prerequisite_check(course, rows, term):
    from .engine import GRADES,term_order
    note=course.get('prerequisite_note','')
    grade_match=re.search(r'\b(C[+\-]?|B[+\-]?|D[+\-]?|A[\-]?)\s*(?:or (?:higher|better)|\.)',note)
    minimum=GRADES.get(grade_match[1],.7) if grade_match else .7
    text=re.sub(r'([A-Z]{2,8})\s*-\s*([A-Z])\s*(\d{3})',r'\1-\2 \3',note)
    # Expand published shorthand (BUS-A 304/307, BUS-T 175/T176).
    def expand(m):
        dept,letter,number,tail=m.groups()
        return dept+'-'+letter+' '+number+' or '+dept+'-'+(tail[0] if tail[0].isalpha() else letter)+' '+tail[-3:]
    text=re.sub(r'([A-Z]{2,8})-([A-Z]) (\d{3})\s*/\s*([A-Z]?\d{3})',expand,text)
    groups=[]
    for clause in re.split(r'\band\b|;|,',text):
        codes=re.findall(r'\b[A-Z]{2,8}-[A-Z] \d{3}\b',clause)
        if codes:groups.append(codes)
    reasons=[];conditional=False;target=term_order(term)
    for group in groups:
        satisfied=False
        for row in rows:
            if row['code'] not in group or row['origin']!='iu':continue
            grade=GRADES.get(row['grade'],GRADES.get(row.get('confirmed_min_grade'),-1))
            if row['status']=='completed' and grade>=minimum:
                satisfied=True
                if row['grade'] not in GRADES:conditional=True
            elif row['status']=='in_progress' and term_order(row['term']) and target and term_order(row['term'])<target:
                satisfied=True;conditional=True
        if not satisfied:reasons.append('Missing prior prerequisite: '+' or '.join(group))
    if reasons:return dict(status='blocked',reasons=reasons)
    if conditional:return dict(status='conditional',reasons=['Depends on completing or confirming prerequisite grades. '+note])
    # The parser only blocks identifiable missing prerequisites; it never turns
    # prose with permission/admission/concurrency conditions into "eligible".
    return dict(status='review',reasons=[note or 'Confirm prerequisites and enrollment eligibility in the official course listing.'])


def evidence(row, requirement, catalog, year):
    from .engine import GRADES
    if row['origin']!='iu' or row['status'] not in ['completed','in_progress']:return None
    course=catalog.courses_for_year(year).get(row['code'],{})
    if course.get('topic_required'):return None
    minimum=GRADES.get(requirement.get('min_grade','D-'),.7)
    if row['status']=='in_progress':return 'conditional'
    if GRADES.get(row['grade'],-1)>=minimum:
        return 'provisional' if requirement.get('residency_required') and row.get('campus')!='bloomington' else 'complete'
    if row['grade'] in ['','I','NR'] and GRADES.get(row.get('confirmed_min_grade'),-1)>=minimum:return 'provisional'
    return None


def assess(catalog, program, rows):
    from .engine import GRADES,history_readiness
    best={}
    for row in rows:
        if row['code'] not in best or GRADES.get(row['grade'],-1)>GRADES.get(best[row['code']]['grade'],-1):best[row['code']]=row
    rules=copy.deepcopy(program['requirements']);results=[];used={}
    # Specific requirements are allocated before broad electives.
    order=sorted(range(len(rules)),key=lambda i:(bool(rules[i].get('min_credits')),len(rules[i]['options'])))
    assigned={}
    for i in order:
        r=rules[i];group=r.get('allocation_group');taken=used.setdefault(group,set()) if group else set()
        if r.get('review_required'):assigned[i]=[];continue
        options=r['options'][:]
        if r.get('code_pattern'):options += [[c] for c in best if re.fullmatch(r['code_pattern'],c)]
        possibilities=[]
        for option in options:
            if taken.intersection(option) or not all(c in best and evidence(best[c],r,catalog,program['year']) for c in option):continue
            mode=max((evidence(best[c],r,catalog,program['year']) for c in option),key=lambda s:{'complete':0,'provisional':1,'conditional':2}[s])
            credit=sum(best[c]['credits'] or 0 for c in option)
            possibilities.append(dict(codes=option,status=mode,credits=credit))
        possibilities.sort(key=lambda p:({'complete':0,'provisional':1,'conditional':2}[p['status']],-p['credits'],p['codes']))
        selections=[];local=set()
        for p in possibilities:
            if local.intersection(p['codes']):continue
            selections.append(p);local.update(p['codes'])
            upper=sum((best[c]['credits'] or 0) for c in local if int(c[-3:])>=400)
            upper_count=sum(int(c[-3:])>=400 for c in local)
            if len(selections)>=r['count'] and sum(p['credits'] for p in selections)>=r.get('min_credits',0) and upper>=r.get('upper_level_credits',0) and upper_count>=r.get('upper_level_count',0):break
        taken.update(local);assigned[i]=selections
    for i,r in enumerate(rules):
        chosen=assigned[i]
        def meets(items):
            cc={c for p in items for c in p['codes']}
            return (len(items)>=r['count'] and sum(p['credits'] for p in items)>=r.get('min_credits',0)
              and sum(best[c]['credits'] or 0 for c in cc if int(c[-3:])>=400)>=r.get('upper_level_credits',0)
              and sum(int(c[-3:])>=400 for c in cc)>=r.get('upper_level_count',0))
        done=[p for p in chosen if p['status']=='complete'];potential=[p for p in chosen if p['status']!='conditional']
        status='review' if r.get('review_required') else 'complete' if meets(done) else 'provisional' if meets(potential) else 'conditional' if meets(chosen) else 'remaining'
        if r.get('selection_review') and status=='complete':status='review'
        results.append(dict(r,status=status,matched=sorted({c for p in chosen for c in p['codes']}),completed_count=len(done),matched_count=len(chosen),remaining_count=max(0,r['count']-len(chosen)),matched_credits=sum(p['credits'] for p in chosen)))
    earned={r['code']:r['credits'] or 0 for r in rows if r['origin']=='iu' and r['status']=='completed' and GRADES.get(r['grade'],-1)>0}
    from .gened import assess as gened
    return dict(program=program,requirements=results,complete=sum(r['status']=='complete' for r in results),automated=sum(not r.get('review_required') for r in results),recorded_credit_subtotal=sum(earned.values()),warnings=['Partial audit: GPA, permissions, equivalencies and remaining policy exceptions require the official degree audit.','Special-topic and abroad courses need review before they can satisfy school requirements.'],readiness=history_readiness(rows),coverage='partial',graduation_verified=False,gened=gened(catalog,program,rows))


def recommend(catalog,program,rows,preferences,offerings=None):
    from .engine import history_readiness
    assessment=assess(catalog,program,rows);ready=history_readiness(rows)
    result=dict(plans=[],candidates=[],blocked=[],assessment=assessment,generation_blocked=not ready['can_generate'],rule_version=program['version'],empty_reason='')
    if not ready['can_generate']:
        result['empty_reason']='Add actual grades or explicitly confirm a minimum passing grade for completed courses. No grades have been assumed.';return result
    # Never recommend a recorded course as a new course. Retakes require review.
    recorded={r['code'] for r in rows if r['status'] in ['completed','in_progress','planned']}
    excluded=set(preferences.get('excluded',[]));courses=catalog.courses_for_year(program['year']);targets={}
    for r in assessment['requirements']:
        if r['status'] not in ['complete','conditional'] and not r.get('review_required'):
            options=r['options']
            if r.get('track'):
                honors=bool(recorded.intersection({'BUS-F 304','BUS-J 304','BUS-M 304','BUS-P 304'}))
                options=[options[1 if honors else 0]]
            for option in options:
                for code in option:targets.setdefault(code,[]).append(r['title'])
    for code,names in targets.items():
        if code in recorded or code in excluded:continue
        c=courses.get(code)
        if not c or not c['credits'] or c.get('topic_required'):continue
        check=prerequisite_check(c,rows,preferences['term'])
        if code in {'BUS-F 370','BUS-M 370','BUS-P 370','BUS-Z 370','BUS-F 304','BUS-M 304','BUS-P 304','BUS-J 304','BUS-I 304'}:
            pending=[r for r in assessment['requirements'] if r['title'].startswith('I-Core prerequisite') and r['status'] not in ['complete','provisional','conditional']]
            if pending:check=dict(status='blocked',reasons=['Finish all I-Core prerequisites with C or higher before I-Core.'])
        if check['status']=='blocked':
            result['blocked'].append(dict(c,eligibility=check));continue
        offering=next((o for o in offerings or [] if o['code']==code and o['term']==preferences['term']),None)
        if offering and offering['status']=='not_listed':continue
        c=dict(c,eligibility=check,offering=offering,targets=names,assigned_requirements=names,
            reason='Option for '+ '; '.join(names)+'. Verify prerequisites before enrollment.',score=20+len(names))
        result['candidates'].append(c)
    result['candidates'].sort(key=lambda c:(-c['score'],c['code']))
    picked=[];total=0;claimed=set();candidate_map={c['code']:c for c in result['candidates']}
    for c in result['candidates']:
        if any(x['code']==c['code'] for x in picked):continue
        core=next((r for r in assessment['requirements'] if r['title'].startswith('Integrated Core') and any(c['code'] in o for o in r['options'])),None)
        bundle=[c]
        if core:
            option=next(o for o in core['options'] if c['code'] in o)
            # I-Core is a coordinated track: never propose isolated components.
            if not all(code in candidate_map or code in recorded for code in option):continue
            bundle=[candidate_map[code] for code in option if code not in recorded]
        if total+sum(x['credits'] for x in bundle)>preferences['max_credits']:continue
        if set(c['targets'])<=claimed:continue
        picked.extend(bundle);total+=sum(x['credits'] for x in bundle);claimed.update(c['targets'])
        if total>=preferences['min_credits'] or len(picked)>=6:break
    if picked:
        result['plans']=[dict(label='Draft for review',status='draft',courses=picked,credits=total,score=0,meets_credit_target=total>=preferences['min_credits'],warnings=[
            'Review required: this is a course shortlist. Prerequisites, I-Core eligibility, concurrent enrollment, honors, seats and meeting times are not verified.',
            'Some listed choices are alternatives. Check each choice against your remaining requirements and official degree audit.',
            'Target-term availability must be confirmed in the Schedule of Classes.'] + ([] if total>=preferences['min_credits'] else ['Reviewed choices do not fill your credit target.']))]
    else:result['empty_reason']='No remaining school options with verified catalog credits are available. Check GenEd Progress and unresolved requirements.'
    return result
