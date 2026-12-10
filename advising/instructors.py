"""Term-specific, account-owned grade summaries from IU Registrar CSV exports.

Uses the CSV column convention documented by Msde-7/iu-enrollment-plus.
No IU credentials or RateMyProfessors scraping is involved.
"""
import csv
import io
import re
from datetime import datetime, timezone
from .engine import normalize_code

SOURCE='https://gradedistribution.registrar.indiana.edu/distribution/index.php'
GRADES=['A+','A','A-','B+','B','B-','C+','C','C-','D+','D','D-','F']
POINTS=[4,4,3.7,3.3,3,2.7,2.3,2,1.7,1.3,1,.7,0]


def parse_registrar_csv(text):
    if not isinstance(text,str) or len(text)>6_000_000:raise ValueError('Choose a Registrar CSV under 6 MB.')
    reader=csv.DictReader(io.StringIO(text.lstrip('\ufeff')))
    required={'TERM','TERM DESCRIPTION','SUBJECT','COURSE','INSTRUCTOR NAME',*GRADES}
    if not required<=set(reader.fieldnames or []):raise ValueError('Use an IU Registrar grade-distribution CSV, not a personal transcript. Required column names are missing.')
    groups={};suppressed=0;duplicates=set();now=datetime.now(timezone.utc).isoformat()
    for n,row in enumerate(reader,2):
        if n>30001:raise ValueError('Import at most 30,000 report rows at once.')
        if any(v is None for v in row.values()) or None in row:raise ValueError('Row '+str(n)+': malformed CSV.')
        if row.get('SMALL CLASS NOTATION','').strip():suppressed+=1;continue
        campus=row.get('CAMPUS',row.get('CAMPUS CODE','BL')).strip().upper()
        if campus not in ['BL','IUB','BLOOMINGTON','IU BLOOMINGTON','INDIANA UNIVERSITY BLOOMINGTON']:raise ValueError('Use a Bloomington Registrar report.')
        instructor=row['INSTRUCTOR NAME'].strip()
        if not instructor:continue
        if len(instructor)>160:raise ValueError('Instructor name is too long.')
        code=normalize_code(row['SUBJECT'].strip()+' '+row['COURSE'].strip())
        raw=row['TERM DESCRIPTION'].strip()
        match=re.fullmatch(r'(Spring|Summer|Fall)\s+(20\d{2})',raw,re.I)
        short=re.fullmatch(r'(SP|SU|FA)(\d{2})',raw,re.I)
        if match:term=match[1].title()+' '+match[2]
        elif short:term={'SP':'Spring','SU':'Summer','FA':'Fall'}[short[1].upper()]+' 20'+short[2]
        else:raise ValueError('Row '+str(n)+': term description must identify Spring, Summer or Fall and year.')
        def count(key):
            value=row.get(key,'').strip()
            if not value:return 0
            if not re.fullmatch(r'\d+',value) or int(value)>200000:raise ValueError('Row '+str(n)+': invalid grade count.')
            return int(value)
        counts=[count(g) for g in GRADES];withdrawals=count('W')+count('WX')
        if not sum(counts) and not withdrawals:continue
        section=row.get('CLASS NUMBER',row.get('CLASS NBR','')).strip()
        if section:
            identity=(code,term,instructor,section)
            if identity in duplicates:continue
            duplicates.add(identity)
        synthetic=row.get('PATHWAY_SYNTHETIC','').strip()=='1'
        key=(code,term,instructor,synthetic)
        into=groups.setdefault(key,dict(course_code=code,term=term,instructor=instructor,counts=[0]*len(GRADES),withdrawals=0,sections=0,synthetic=synthetic,imported_at=now))
        into['counts']=[a+b for a,b in zip(into['counts'],counts)];into['withdrawals']+=withdrawals;into['sections']+=1
    records=[]
    for r in groups.values():
        graded=sum(r['counts'])
        counts=r.pop('counts');r.update(graded_students=graded,average_gpa=round(sum(a*b for a,b in zip(counts,POINTS))/graded,2) if graded else None,a_percent=round(100*sum(counts[:3])/graded,1) if graded else None,source_url=SOURCE)
        records.append(r)
    if not records:raise ValueError('No unsuppressed instructor grade summaries found. Existing data was not changed.')
    if len({r['synthetic'] for r in records})>1:raise ValueError('Do not mix synthetic and real evidence in one import.')
    if len(records)>10000:raise ValueError('Choose a smaller report.')
    return dict(records=records,suppressed_rows=suppressed,requires_confirmation=True)


def instructor_history(records,code,term=None):
    code=normalize_code(code)
    if term and not re.fullmatch(r'(Spring|Summer|Fall) 20\d{2}',term):raise ValueError('Use an explicit semester, such as Spring 2026.')
    available=sorted({r['term'] for r in records if r['course_code']==code})
    matches=[r for r in records if r['course_code']==code and (not term or r['term']==term)]
    matches=sorted(matches,key=lambda r:(r['term'],r['instructor']))
    return dict(course_code=code,requested_term=term,available_terms=available,records=matches[:20],truncated=len(matches)>20,
        status='historical_evidence' if matches else 'no_imported_evidence',
        interpretation='These are historical aggregate grades, not teaching-quality scores, individual student outcomes, or proof of future teaching assignments. Compare the same course and term, show sample sizes, and do not infer causation. Small sections may be withheld. Synthetic records must be labeled as illustrative, never real IU results.',
        provenance='User-imported CSV; not independently fetched or verified by Pathway.',future_section_assignment='unverified',ratemyprofessors='Not fetched. Open RMP separately; its cumulative ratings are not last-semester course results.')
