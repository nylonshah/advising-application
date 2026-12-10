"""Local lexical retrieval over dated, official bulletin passages."""
import math
import re
from collections import Counter

STOP=set('the a an and or to of in is my i me for what which can should take next semester please help'.split())

def tokens(text):return [w for w in re.findall(r'[a-z0-9]+',text.lower()) if w not in STOP and len(w)>1]

def search(catalog,program_id,query,limit=5):
    program=catalog.program(program_id);terms=Counter(tokens(query));pool=[]
    source_id=program.get('source_id',program['year']+':major')
    primary=getattr(catalog,'sources',{}).get(source_id,{}).get('url','')
    allowed_urls={primary}
    for rule in program.get('requirements',[]):
        url=getattr(catalog,'sources',{}).get(rule.get('source_id'),{}).get('url','')
        if url:allowed_urls.add(url)
    for doc in catalog.bulletin_documents:
        if doc['year']!=program['year']:continue
        if doc['school'] not in [program.get('school','Luddy'),'GenEd']:continue
        if primary and '/Undergrad/Plan/Detail?' in doc['url'] and doc['url'] not in allowed_urls:continue
        if primary and '/degree-programs/bs-' in primary and '/degree-programs/bs-' in doc['url']:
            degree_prefix=primary.rsplit('/',1)[0]+'/'
            if not doc['url'].startswith(degree_prefix):continue
        for chunk in doc['chunks']:
            pool.append((doc,chunk,Counter(tokens(chunk['text']))))
    frequency=Counter(w for _,_,counts in pool for w in terms if w in counts)
    ranked=[]
    for doc,chunk,counts in pool:
        score=sum((1+math.log(1+len(pool)/(1+frequency[w])))*min(counts[w],3) for w in terms if counts[w])
        if doc['url']==primary:score+=20
        score+=sum(3 for w in terms if w in tokens(doc['title']))
        if score>0:ranked.append((score,chunk['id'],dict(id=chunk['id'],source_id=doc['id'],title=doc['title'],text=chunk['text'],url=doc['url'],year=doc['year'])))
    ranked.sort(key=lambda item:(-item[0],item[1]))
    selected=[];per_document=Counter()
    for _,_,item in ranked:
        if per_document[item['source_id']]>=2:continue
        selected.append(item);per_document[item['source_id']]+=1
        if len(selected)>=limit:break
    return selected
