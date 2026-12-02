"""Shared Common Ground checks, with approval evidence tied to the taken term."""
import itertools
import re


def academic_year(term):
    m=re.fullmatch(r'(Spring|Summer|Fall) (20\d{2})',term or '')
    if not m:return None
    start=int(m[2])-(m[1]=='Spring')
    return '{}-{}'.format(start,start+1)


def assess(catalog, program, rows):
    from .engine import GRADES, term_order
    entries=catalog.data.get('gened_approvals',[])
    areas={a:[] for a in ['EC','MM','AH','SH','NM','WC','WL']};issues=[]
    for index,row in enumerate(rows):
        if row['status'] not in ['completed','in_progress']:continue
        if row['origin']!='iu':
            issues.append(dict(code=row['code'],reason='External credit needs an official IU equivalency or milestone.'));continue
        if row['status']=='completed' and row['grade'] in ['P','S','W','F']:continue
        if row['status']=='completed' and row['grade'] not in GRADES and not row.get('confirmed_min_grade'):
            issues.append(dict(code=row['code'],reason='A final letter grade or explicit minimum-grade confirmation is needed.'));continue
        year=academic_year(row['term']);taken=term_order(row['term'])
        possible=[a for a in entries if a['code']==row['code'] and a['year']==(year or program['year'])]
        for a in possible:
            if taken and ((a['first_term'] and taken<term_order(a['first_term'])) or (a['last_term'] and taken>term_order(a['last_term']))):continue
            minimum=2 if a['area']=='EC' else .7
            grade=GRADES.get(row['grade'],GRADES.get(row.get('confirmed_min_grade'),-1))
            if row['status']=='completed' and grade<minimum:continue
            # W170 is a specific approved topic; no silent topic inference.
            topic_ok=row['code']!='ENG-W 170' or 'projects in reading and writing' in row.get('topic','').lower()
            mode='conditional' if row['status']=='in_progress' else 'complete' if year and row['grade'] in GRADES and topic_ok else 'provisional'
            item=dict(a,credits=row['credits'] or 0,status=mode,row=index, campus=row.get('campus','unknown'))
            existing=next((x for x in areas[a['area']] if x['code']==item['code']),None)
            rank={'complete':0,'provisional':1,'conditional':2}
            if existing is None:areas[a['area']].append(item)
            elif rank[item['status']]<rank[existing['status']]:areas[a['area']].remove(existing);areas[a['area']].append(item)
        if not possible and row['status']=='completed':
            issues.append(dict(code=row['code'],reason='No approval found for the recorded term in the imported 2024–27 lists.'))

    def result(key,title,items,count,credits, predicate=None, note=''):
        items=sorted(items,key=lambda x:({'complete':0,'provisional':1,'conditional':2}[x['status']],-x['credits'],x['code']))
        def meets(sub):return len(sub)>=count and sum(x['credits'] for x in sub)>=credits and (not predicate or predicate(sub))
        done=[x for x in items if x['status']=='complete']
        provisional=[x for x in items if x['status']!='conditional']
        status='complete' if meets(done) else 'provisional' if meets(provisional) else 'conditional' if meets(items) else 'remaining'
        return dict(id=key,title=title,status=status,matched=[x['code'] for x in items],courses=items,
                    completed_credits=sum(x['credits'] for x in done),projected_credits=sum(x['credits'] for x in items),min_credits=credits,count=count,note=note)

    ec=result('EC','English composition',areas['EC'],1,0,note='One approved course with C or higher. W170 requires the approved topic.')
    mm_items=areas['MM']
    # D116 and D117 constitute one sequence, never two independent alternatives.
    mm_options=[[x] for x in mm_items if x['code'] not in ['MATH-D 116','MATH-D 117']]
    pair=[x for x in mm_items if x['code'] in ['MATH-D 116','MATH-D 117']]
    if len(pair)==2:mm_options.append(pair)
    best=None
    for option in mm_options or [[]]:
        used={x['code'] for x in option}
        nm=[x for x in areas['NM'] if x['code'] not in used]
        nm_done=sum(x['credits'] for x in nm if x['status']=='complete')
        score=(sum({'complete':1000,'provisional':100,'conditional':10}[x['status']] for x in option),nm_done)
        if best is None or score>best[0]:best=(score,option,nm)
    _,mm_chosen,nm=best
    mm=result('MM','Mathematical modeling',mm_chosen,len(mm_chosen) or 1,0,note='One approved course or the D116 + D117 sequence; courses used here cannot also fill N&M.')
    ah=result('AH','Arts and humanities',areas['AH'],2,6)
    sh=result('SH','Social and historical studies',areas['SH'],2,6)
    labs={'ANAT-A 225','BIOL-L 100','CHEM-C 103','PHSL-P 225','PHYS-P 201','PHYS-P 202'}
    if program['year']=='2026-2027':labs.add('PHYS-P 221')
    def nm_meets(sub):
        return (len(sub)>=2 and sum(x['credits'] for x in sub)>=5 and any(x['natural_science'] for x in sub)) or any(x['code'] in labs and x['credits']>=5 for x in sub)
    nm_result=result('NM','Natural and mathematical sciences',nm,1,5,nm_meets,note='Two approved courses totaling at least 5 credits, including a natural science; or one listed 5-credit lab course.')
    wc=result('WLC','World languages and cultures',areas['WC'],2,6,note='Two world-culture courses totaling 6 credits, or an approved language/proficiency/international-experience route.')
    endpoints=[x for x in areas['WL'] if re.search(r'(?:intermediate|second.year).*?\bII\b',x['title'],re.I)]
    language=result('WLC','World languages and cultures',endpoints,1,0)
    if {'complete':3,'provisional':2,'conditional':1,'remaining':0}[language['status']]>{'complete':3,'provisional':2,'conditional':1,'remaining':0}[wc['status']]:
        wc.update(status=language['status'],matched=language['matched'],courses=language['courses'],route='language')
    else:wc['route']='world cultures'
    # Residence counts each course once even when it has multiple attributes.
    resident={x['code']:x for a in [ec,mm,ah,sh,nm_result,wc] for x in a['courses'] if x['campus']=='bloomington' and x['status']=='complete'}
    residence=result('residence','Common Ground at Bloomington',list(resident.values()),1,6,note='At least 6 Common Ground credits completed in residence at Bloomington. Set campus on each course.')
    results=[ec,mm,ah,sh,nm_result,wc,residence]
    return dict(requirements=results,complete=sum(x['status']=='complete' for x in results),total=7,issues=issues,
        source_url='https://bulletins.iu.edu/iub/general-education/'+program['year']+'/requirements/index.shtml',
        note='Provisional means the grade, term or approved topic still needs confirmation. Language placement, accelerated-language routes, study abroad, ICC milestones and external credits require equivalency review. School Shared Goals are separate from Common Ground.')
