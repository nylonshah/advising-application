"""Normalize published school requirements and historical GenEd approvals.

Run fetch_iub_sources.py first. Ambiguous policies stay visible review items;
the importer never turns a paragraph of prose into a completion claim.
"""
import copy
import json
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup
from fetch_iub_sources import CACHE, GENED_ROOT, ROOT, YEARS, content, fetch

CODE = re.compile(r"\b([A-Z]{2,8})\s*[-–]\s*([A-Z])\s*(\d{3})\b")
COURSES, SOURCES = {}, {}


def codes(text):
    return list(dict.fromkeys("{}-{} {}".format(*m.groups()) for m in CODE.finditer(text)))


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def source(entry):
    key = entry['year']+":"+entry['school'].lower().replace("'", "")+":"+slug(entry['title'])
    SOURCES[key] = dict(id=key, title=entry['title'], year=entry['year'], school=entry['school'], url=entry['url'], checked_at="2026-12-02", status="official")
    return key


def record_courses(node, year, sid):
    text = node.get_text(" ", strip=True)
    for li in node.find_all('li'):
        clone = copy.copy(li)
        for el in clone.find_all(['ul', 'ol', 'em']):
            el.decompose()
        line = clone.get_text(" ", strip=True).replace('\xa0', ' ')
        line = re.split(r'\((?:P|R)\s*:|\bP:',line)[0]
        if not CODE.match(line):continue
        found = codes(line)
        credit = re.search(r"\((\d+(?:\.\d+)?)\s*(?:credits?|cr\.)", line, re.I)
        for code in found[:1]:
            title = line.split(':',1)[1] if ':' in line[:60] else re.sub(r"^.*?\d{3}\s*:?\s*", "", line)
            title=title.split('(')[0].strip()[:130]
            prereq = li.find('em')
            inline=re.search(r'(?:\(P:|\bP:)\s*(.*?)(?:\)|$)',li.get_text(' ',strip=True))
            record=dict(code=code, year=year, title=title or code,
                credits=float(credit[1]) if credit else None,
                prerequisites=None, prerequisite_note=prereq.get_text(' ',strip=True) if prereq else 'P: '+inline[1] if inline else '',
                source_id=sid, tags=[], topic_required=bool(re.search(r'topic|approved only',line,re.I)))
            if (year,code) not in COURSES or COURSES[(year,code)]['credits'] is None:COURSES[(year,code)]=record
    return text


def req(sid, name, options, count=1, **extra):
    return dict(dict(id=slug(name), title=name, options=options, count=count, source_id=sid,
                min_grade="D-", note=""), **extra)


def review(sid, name, note):
    return req(sid, name, [], review_required=True, note=note)


def kelley_core(year, entries):
    core = {re.search(r'/Detail/(\d+)',e['url'])[1]:e for e in entries}
    ids = {k:source(v) for k,v in core.items()}
    for k,e in core.items(): record_courses(content(fetch(e['url'])), year, ids[k])
    base = [
      ("English composition",["ENG-W 131","ENG-W 170","ENG-W 171","CMLT-C 110"]),
      ("Business presentations",["BUS-C 104","BUS-C 106"]),
      ("Kelley Compass 1",["BUS-T 175","BUS-T 176"]),
      ("Business computing",["BUS-K 201","BUS-K 204"]),
      ("Introductory accounting",["BUS-A 100"]),
      ("Business microeconomics",["ECON-B 251","ECON-S 251"]),
      ("Business writing",["BUS-C 204","BUS-C 205"]),
      ("Kelley Compass 2",["BUS-T 275","BUS-T 276"]),
      ("Technology and business analysis",["BUS-K 303","BUS-K 304"]),
      ("Legal environment of business",["BUS-L 201","BUS-L 293"]),
      ("Financial reporting and analysis",["BUS-A 304","BUS-A 307"]),
      ("Management accounting and analysis",["BUS-A 306","BUS-A 309"]),
      ("Statistics for business",["ECON-E 370","ECON-S 370","STAT-S 301","STAT-S 350","MATH-M 365"]),
      ("Business, government and society",["BUS-G 202"]),
      ("Global business environments",["BUS-D 270"]),
      ("Global business analysis or immersion",["BUS-D 271","BUS-X 272"])]
    result = []
    for name, pool in base:
        r=req(ids['2'],"I-Core prerequisite · "+name, [[c] for c in pool], allocation_group="kelley-precore", residency_required=name!="English composition")
        r['min_grade']='C'
        if 'immersion' in name: r['code_pattern']=r"BUS-[A-Z] 272" if year=='2026-2027' else r"BUS-[A-Z] 27[12]"
        result.append(r)
        original=COURSES.get((year,pool[0]))
        if original:
            for alternative in pool[1:]:
                COURSES.setdefault((year,alternative),dict(original,code=alternative))
    math = [["MATH-B 110"]]
    if year != '2026-2027': math += [[c] for c in ['MATH-M 119','MATH-M 211','MATH-S 211']]
    if year == '2024-2025': math += [[c] for c in ['MATH-M 118','MATH-S 118','MATH-J 113']]+[['MATH-D 116','MATH-D 117']]
    r=req(ids['2'],'I-Core prerequisite · Math for business',math,residency_required=True);r['min_grade']='C';result.append(r)
    if year=='2026-2027':
        for c in ['BUS-X 101','BUS-X 201']:
            result.append(req(ids['2'],'Required AI course · '+c,[[c]]))
    for name,pool in [('Business macroeconomics',['ECON-B 252']),('Business ethics',['BUS-L 375','BUS-L 376'])]:
        result.append(req(ids['3'],name,[[c] for c in pool]))
    # Entire tracks are alternatives, never a mixture of standard and honors components.
    result.append(req(ids['5'],'Integrated Core · standard or honors track',[
        ['BUS-F 370','BUS-M 370','BUS-P 370','BUS-Z 370'],
        ['BUS-F 304','BUS-J 304','BUS-M 304','BUS-P 304','BUS-I 304']], track=True))
    result.append(req(ids['3'],'Post I-Core · standard or honors track',[
        ['BUS-J 375','BUS-T 375'],['BUS-Z 304']],track=True))
    result.append(review(ids['2'],'Kelley admission, honors and residency policies',
        'Admission, honors eligibility, course residency, permissions, waivers and Compass T255 exceptions require review. I-Core prerequisites require C or higher.'))
    result.append(review(ids['3'],'Degree credits and GPA',
        '120 degree-applicable credits, cumulative GPA of 2.0 and major GPA of 2.0 must be checked against the official degree audit; imported credits are a subtotal.'))
    return result


def kelley_major(entry):
    sid=source(entry); s=content(fetch(entry['url'])); record_courses(s,entry['year'],sid)
    out=[]
    for h in s.find_all('h4'):
        title=h.get_text(' ',strip=True); lower=title.lower(); block=h.parent.parent
        if not ('required course' in lower or 'elective' in lower): continue
        lists=block.find_all('ul',recursive=False)
        if 'required' in lower and 'elective' not in lower:
            for u in lists:
                for li in u.find_all('li',recursive=False):
                    clone=copy.copy(li)
                    for x in clone.find_all('em'): x.decompose()
                    line=clone.get_text(' ',strip=True)
                    nested=clone.find('ul')
                    if nested and re.search(r'choose|one of',line,re.I):
                        pool=[]
                        for child in nested.find_all('li',recursive=False):
                            cc=codes(child.get_text(' ',strip=True))
                            if cc:pool.append([cc[0]])
                        if pool: out.append(req(sid,entry['title']+' · required choice',pool,allocation_group=sid))
                    else:
                        for x in clone.find_all(['ul','ol']):x.decompose()
                        line=clone.get_text(' ',strip=True); cc=codes(line)
                        if not cc: continue
                        # Multiple full codes on a line are only accepted as alternatives
                        # when the published sentence explicitly says "or".
                        if len(cc)>1 and not re.search(r'\bor\b',line,re.I):
                            out.append(review(sid,entry['title']+' · '+cc[0]+' alternatives','This substitution or sequence needs source review.'));continue
                        r=req(sid,entry['title']+' · '+cc[0],[[c] for c in cc],allocation_group=sid)
                        if entry['code']=='FINBSB' and cc[0] in ['BUS-F 303','BUS-F 305']:r['min_grade']='C-'
                        out.append(r)
        else:
            # Multiple labeled subgroups have independent minima (e.g. sales A/B).
            current=title; subgroups=[]
            for el in block.find_all(['p','h5','ul'],recursive=False):
                if el.name!='ul':
                    t=el.get_text(' ',strip=True)
                    if 'Group ' in t:current=t
                else: subgroups.append((current,el))
            if not subgroups:continue
            grouped={}
            for label,u in subgroups:grouped.setdefault(label,[]).append(u)
            for label,uls in grouped.items():
                pool=[]
                for u in uls:
                    for li in u.find_all('li',recursive=False):
                        clone=copy.copy(li)
                        for x in clone.find_all(['ul','ol','em']):x.decompose()
                        cc=codes(clone.get_text(' ',strip=True))
                        if cc:pool.append([cc[0]])
                pool=list(dict.fromkeys(tuple(x) for x in pool))
                credit=re.search(r'\b(\d+(?:\.\d+)?)\s*credit',label,re.I)
                credit=float(credit[1]) if credit else None
                if not pool:continue
                r=req(sid,entry['title']+' · '+label,[list(x) for x in pool],min_credits=credit or 0,allocation_group=sid)
                if not credit and not re.search(r'choose one|elective course\b',label,re.I):r.update(review_required=True,note='The elective minimum needs structured review.')
                upper=re.search(r'(?:at least|minimum of)\s*(\d+)\s*credits.*?400',label,re.I)
                if upper:r['upper_level_credits']=float(upper[1])
                if re.search(r'one course.*?400',label,re.I):r['upper_level_count']=1
                out.append(r)
    out.append(review(sid,entry['title']+' · policies and exceptions',
        'Major GPA, double-major substitutions, cross-major overlap limits, prerequisites and special topics need confirmation in the linked bulletin. Topic, abroad and permission courses are excluded from automatic matching when their applicability is uncertain.'))
    for i,r in enumerate(out):r['id']=slug(entry['title'])+'-'+str(i)
    return out


NUMBERS={'one':1,'two':2,'three':3,'four':4,'five':5,'six':6,'seven':7,'eight':8,'nine':9,'ten':10,'eleven':11,'twelve':12,'thirteen':13,'fourteen':14}


def oneill(entry):
    sid=source(entry);s=content(fetch(entry['url']));node=s.select_one('#image_hd_content content') or s.select_one('#image_hd_content') or s
    record_courses(node,entry['year'],sid)
    # Each public-affairs major starts at an explicitly named source heading.
    major_names=[]
    for st in node.find_all('strong'):
        t=st.get_text(' ',strip=True)
        if t.endswith(' Major') and len(t)<100 and t not in major_names:major_names.append(t)
    sections={"shared":[]};section='shared';context='';pending=None
    for el in node.children:
        if isinstance(el,str):
            t=el.strip()
            if t:context=(context+' '+t)[-1000:]
            continue
        text=el.get_text(' ',strip=True).replace('\xa0',' ')
        head=next((n for n in major_names if text.startswith(n)),None)
        if head:
            section=head;sections.setdefault(section,[]);context='';pending=None;continue
        if el.name!='ul':
            context=(context+' '+text)[-1100:]
            # Standalone numbered requirements are prose, e.g. K300 and economics.
            if re.match(r'^\d+\.',text) and codes(text):
                cc=codes(re.split(r'\(P:',text)[0]);sections[section].append(req(sid,text[:65],[[c] for c in cc],allocation_group=sid+':'+section))
            continue
        lines=[]
        for li in el.find_all('li',recursive=False):
            line=re.split(r'\((?:P|R)\s*:|\bP:',li.get_text(' ',strip=True))[0]
            cc=codes(line)
            if cc:lines.append((cc,line))
        if not lines:continue
        choice=re.search(r'\b('+'|'.join(NUMBERS)+r'|\d+)\s+(?:of (?:the )?following|courses? (?:from|in))',context,re.I)
        if re.search(r'one of (?:the )?following',context,re.I): choice_n=1
        elif choice:choice_n=NUMBERS.get(choice[1].lower(),int(choice[1]) if choice[1].isdigit() else 1)
        else:choice_n=None
        # A thematic heading can continue an already-started elective pool.
        if pending and not choice_n and not re.search(r'following .*?courses|core|requirements|minimum|list [123]',context,re.I):
            pending['options'] += [[c] for cc,_ in lines for c in cc];context='';continue
        if choice_n:
            pool=[[c] for cc,_ in lines for c in cc]
            name=re.sub(r'\s+',' ',context).strip()[-140:]
            r=req(sid,name or 'Course selection',pool,count=choice_n,allocation_group=sid+':'+section)
            if re.search(r'at least .*?SPEA|no more than .*?non.?\s*SPEA|each of|must be from|minimum|List 3',context,re.I):
                r['selection_review']=True
                r['note']='Additional school or category distribution conditions require review.'
            sections[section].append(r);pending=r if choice_n>1 else None
        else:
            pending=None
            for cc,line in lines:
                # Printed lists under "core" / "following courses" are required.
                known=bool(re.search(r'core|following .*?courses|following courses|Experiential Learning',context,re.I))
                if known:
                    sections[section].append(req(sid,line[:85],[[c] for c in cc],allocation_group=sid+':'+section))
                else:
                    sections[section].append(review(sid,line[:85],'This source list needs review for its selection, credit or topic conditions.'))
        context=''
    # Preserve ambiguous program constraints rather than claiming full-degree coverage.
    programs=[]
    for name in major_names or [entry['title']]:
        rules=copy.deepcopy(sections['shared']+sections.get(name,[]))
        if name=='Public Management and Leadership Major':
            context_rule=next((r for r in rules if 'Context Courses:' in r['title']),None)
            skills_rule=next((r for r in rules if 'Skills courses:' in r['title']),None)
            if context_rule and skills_rule:
                context_rule.update(count=2,selection_review=False,title='Major electives · two Context courses')
                skills_rule.update(count=2,title='Major electives · two Skills courses')
                rules.append(req(sid,'Major electives · one additional Context or Skills course',context_rule['options']+skills_rule['options'],allocation_group=sid+':'+name))
        rules.append(review(sid,'Program policies, GPA, residency and remaining electives',
            'Check required GPA, 120 applicable credits, experiential exemptions, writing assignments, residency and restrictions in the official degree audit. Unencoded lists and joint-degree requirements remain review items.'))
        for i,r in enumerate(rules):r['id']='oneill-'+str(i)
        if 'env-science' in entry['url']:
            # Joint College/O'Neill rules: encode unambiguous foundational sequences;
            # retain the detailed concentration/capstone policies as one review item.
            rules=[]
            foundational=[('Calculus', [['MATH-M 211'],['MATH-S 211'],['MATH-M 119','MATH-M 120'],['MATH-V 119','MATH-M 120']]),
              ('Statistics',[[c] for c in ['SPEA-K 300','EAS-E 314','GEOG-G 488','STAT-S 303','STAT-S 350']]),
              ('Computation',[[c] for c in ['CSCI-A 110','CSCI-A 321','GEOG-G 250','SPEA-V 261']]),
              ('Chemistry lecture',[[c] for c in ['CHEM-C 117','CHEM-H 117','CHEM-J 117']]),
              ('Chemistry laboratory',[[c] for c in ['CHEM-C 127','CHEM-H 127']]),
              ('Organic chemistry',[[c] for c in ['CHEM-C 341','CHEM-R 340','CHEM-S 341']]),
              ('Physics',[[c] for c in ['PHYS-P 201','PHYS-P 221','PHYS-H 221']]),
              ('Biology I',[[c] for c in ['BIOL-L 111','BIOL-E 111']]),
              ('Biology II',[[c] for c in ['BIOL-L 112','BIOL-E 112']]),
              ('Environmental science introduction',[['SPEA-E 272']])]
            # Only retain a listed alternative actually present in this year's page.
            published=set(codes(node.get_text(' ',strip=True)))
            for label,opts in foundational:
                opts=[o for o in opts if set(o)<=published]
                if opts:
                    r=req(sid,label,opts);r['min_grade']='C-';rules.append(r)
            rules.append(review(sid,'Joint-degree breadth, concentration and capstone requirements','College language, critical approaches, writing, oral communication, diversity, environmental-science electives and capstone conditions need review in the linked year-specific bulletin.'))
        title=name.removesuffix(' Major') if hasattr(name,'removesuffix') else name.replace(' Major','')
        degree=re.search(r'\(([^)]+)\)',entry['title'])
        programs.append(dict(id='iub-oneill-'+slug(title)+'-'+entry['year'],school="O'Neill",title=title,degree=degree[1] if degree else entry['title'],major=title,year=entry['year'],version='iub-pathways-2026-12-02',engine='pathway-v1',requirements=rules,source_id=sid,coverage='partial'))
    return programs


def environmental_studies(year):
    root='https://bulletin.college.indiana.edu'
    current=BeautifulSoup(fetch(root+'/programs/4268/ENVSUSTBA'),'html.parser')
    link=next(a['href'] for a in current.select('#bull_yr_menu a') if year[:4]+'-'+year[-2:] in a.get_text())
    entry=dict(school="O'Neill",year=year,title='Environmental and Sustainability Studies',url=root+link)
    sid=source(entry);s=content(fetch(entry['url']));rules=[]
    for title in ['Introduction to Sustainability Studies','Human-Environment Systems','Communication','Data Collection and Analysis','Environmental Science','Economics']:
        h=next((h for h in s.find_all('strong') if h.get_text(strip=True).rstrip('.')==title),None)
        if h:
            ul=h.parent.find('ul',recursive=False)
            pool=[]
            if ul:
                for li in ul.find_all('li',recursive=False):
                    text=li.get_text(' ',strip=True);cc=codes(text)
                    if cc and 'Approved topics:' not in text:pool.append([cc[0]])
                record_courses(ul,year,sid)
            if pool:
                r=req(sid,title,pool,allocation_group=sid);r['min_grade']='C-';rules.append(r)
    rules.append(review(sid,'Concentration and College degree requirements','Complete a published concentration or an approved individualized 12-credit concentration. Major credit, upper-division, residency, CASE, GPA and College breadth rules need review.'))
    return dict(id='iub-oneill-environmental-and-sustainability-studies-'+year,school="O'Neill",title=entry['title'],major=entry['title'],degree='B.A. Environmental and Sustainability Studies',year=year,version='iub-pathways-2026-12-02',engine='pathway-v1',requirements=rules,source_id=sid,coverage='partial')


def gened():
    approvals=[]
    for year in YEARS:
        sid=source(dict(year=year,school='IUB',title='GenEd approved courses',url=GENED_ROOT+'?academicYear='+year))
        s=content(fetch(GENED_ROOT+'fetch-result.php',dict(gened='all',keyword='',interests='',departments='',openSeatsTerm='',approvalTerm='4'+year[2:4]+'0',limit='10000',view='list',page='1')))
        for a in s.select('.fetch-details'):
            label=a.get('data-label','');cc=codes(label)
            if not cc:continue
            area=a.select_one('.rvt-badge').get_text(strip=True)
            parent=a.find_parent('li');text=(parent or a).get_text(' ',strip=True)
            first=re.search(r'First term of approval:\s*((?:Spring|Summer|Fall) \d{4})',text)
            last=re.search(r'Final term of approval:\s*((?:Spring|Summer|Fall) \d{4})',text)
            approvals.append(dict(code=cc[0],title=label.split(cc[0],1)[-1].strip(),area=area.replace('*',''),natural_science='*' in a.get_text(' ',strip=True),year=year,first_term=first[1] if first else None,last_term=last[1] if last else None,source_id=sid))
    return approvals


def main():
    entries=json.loads((CACHE/'manifest.json').read_text());programs=[];comajors=[]
    for year in YEARS:
        core=kelley_core(year,[e for e in entries if e['year']==year and e['kind']=='degree-core'])
        for e in entries:
            if e['year']!=year:continue
            if e['school']=='Kelley' and e['kind'] in ['major','co-major']:
                rules=kelley_major(e)
                p=dict(id='iub-kelley-'+e['code'].lower()+'-'+year,school='Kelley',title=e['title'],major=e['title'],degree='B.S. Business',year=year,version='iub-pathways-2026-12-02',engine='pathway-v1',requirements=copy.deepcopy(core)+rules,source_id=source(e),coverage='partial')
                if e['kind']=='major':programs.append(p)
                else:p['requirements']=rules;comajors.append(p)
            elif e['school']=="O'Neill":
                programs.extend([environmental_studies(year)] if 'arts-env' in e['url'] else oneill(e))
    approvals=gened()
    payload=dict(programs=programs,co_majors=comajors,courses=list(COURSES.values()),sources=list(SOURCES.values()),gened_approvals=approvals,checked_at='2026-12-02')
    target=ROOT/'data/iub_catalog.json';target.write_text(json.dumps(payload,indent=2)+'\n')
    print(json.dumps(dict(programs=len(programs),co_majors=len(comajors),courses=len(COURSES),approvals=len(approvals),output=str(target))))


if __name__=='__main__':main()
