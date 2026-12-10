"""Fetch official bulletin passages for chat; no student information is fetched."""
import concurrent.futures
import datetime
import hashlib
import gzip
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from bs4 import BeautifulSoup

ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/'data/staging/chat'
YEARS=['2024-2025','2025-2026','2026-2027']

def fetch(url):
    CACHE.mkdir(parents=True,exist_ok=True)
    p=CACHE/(hashlib.sha256(url.encode()).hexdigest()+'.html')
    if not p.exists():
        req=urllib.request.Request(url.replace(' ','%20'),headers={'User-Agent':'Pathway bulletin reference demo'})
        with urllib.request.urlopen(req,timeout=25) as r:p.write_bytes(r.read(4000000))
    return p.read_text(errors='replace')

def main():
    jobs={};programs=[];documents=[];failures=[];courses=[]
    for file in ['catalog.json','iub_catalog.json']:
        d=json.loads((ROOT/'data'/file).read_text())
        for s in d['sources']:jobs[s['url']]=(s.get('school','Luddy'),s['year'])
    manifest=json.loads((ROOT/'data/staging/iub/manifest.json').read_text())
    for s in manifest:jobs[s['url']]=(s['school'],s['year'])
    # Discover all undergraduate Luddy degree/specialization and course pages.
    for year in YEARS:
        base='https://bulletins.iu.edu/iub/sice/'+year+'/undergraduate/'
        frontier=[base+'index.shtml',base+'degree-programs/index.shtml',base+'courses/index.shtml'];seen=set()
        for depth in range(6):
            next_urls=[]
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                fetched=list(pool.map(safe_fetch,frontier))
            for url,html,error in fetched:
                seen.add(url)
                if error:failures.append(dict(url=url,error=error));continue
                jobs[url]=('Luddy',year)
                soup=BeautifulSoup(html,'html.parser');main=soup.select_one('#content') or soup.select_one('main') or soup
                for a in main.find_all('a',href=True):
                    link=urllib.parse.urljoin(url,a['href']).split('#')[0]
                    if link.startswith(base) and link.endswith('.shtml') and any(x in link for x in ['degree-programs/','courses/','general-requirements/']) and link not in seen:
                        next_urls.append(link)
            frontier=sorted(set(next_urls)-seen)
            if not frontier:break
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for url,html,error in pool.map(safe_fetch,sorted(jobs)):
            if error:failures.append(dict(url=url,error=error));continue
            school,year=jobs[url]
            if '/general-education/' in url:school='GenEd'
            soup=BeautifulSoup(html,'html.parser')
            content=soup.select_one('main') or soup.select_one('#content') or soup
            for el in content.select('script,style,nav,header,footer,.breadcrumb,.breadcrumbs'):el.decompose()
            title=soup.title.get_text(' ',strip=True) if soup.title else url
            heading=content.find('h1')
            if heading:title=heading.get_text(' ',strip=True)
            text='\n'.join(t.strip() for t in content.get_text('\n',strip=True).splitlines() if t.strip())
            if len(text)<80:continue
            sid='bulletin:'+hashlib.sha256(url.encode()).hexdigest()[:16]
            chunks=[]
            for start in range(0,len(text),1400):
                passage=text[max(0,start-180):start+1600]
                chunks.append(dict(id=sid+':'+str(start),text=passage))
            if school=='Luddy' and '/courses/' in url:
                for element in content.find_all(['li','p']):
                    if element.find(['li','p']):continue
                    line=' '.join(element.get_text(' ',strip=True).split())
                    match_course=re.match(r'([A-Z]{2,8})-([A-Z])\s*(\d{3})\s+(.+?)\s*\((\d+(?:\.\d+)?)\s*cr\.\)',line)
                    if match_course:
                        dept,letter,number,name,credits=match_course.groups()
                        if int(number)>=500:continue
                        note=line[match_course.end():].strip()
                        prereq=re.search(r'(?:^|\s)P:\s*(.*?)(?=\. |$)',note)
                        courses.append(dict(code=dept+'-'+letter+' '+number,title=name,credits=float(credits),year=year,source_id=sid,description=note,prerequisite_note=prereq[1] if prereq else '',topic_required='topic' in name.lower()))
            documents.append(dict(id=sid,title=title,url=url,school=school,year=year,checked_at=str(datetime.date.today()),chunks=chunks))
            if school=='Luddy' and '/degree-programs/' in url:
                match=re.search(r'/degree-programs/(bs-[^/]+|ba-[^/]+)(?:/|\.shtml)',url)
                if match and any(x in match[1] for x in ['computer-science','data-science','informatics','intelligent','intellgient','cybersecurity','computer-engineering']):
                    # Include degree landing pages only, not specializations as independent majors.
                    if url.endswith('/'+match[1]+'.shtml') or url.endswith('/'+match[1]+'/index.shtml') or any(x in url for x in ['basic-degree-req','luddy-degree-major-req']):
                        programs.append(dict(id='luddy:'+year+':'+match[1],school='Luddy',title=match[1][3:].replace('-',' ').title().replace('Intellgient','Intelligent'),major=match[1][3:].replace('-',' ').title().replace('Intellgient','Intelligent'),degree=match[1][:2].upper(),year=year,version='bulletin-rag-v1',engine='pathway-v1',requirements=[],source_id=sid,coverage='retrieval-only'))
    output=dict(courses=list({(c["code"],c["year"]):c for c in courses}.values()),documents=documents,programs=list({p['id']:p for p in programs}.values()),failures=list({f['url']:f for f in failures}.values()))
    (ROOT/'data/bulletin_corpus.json.gz').write_bytes(gzip.compress(json.dumps(output,ensure_ascii=False).encode(),mtime=0))
    print('Documents',len(documents),'passages',sum(len(d['chunks']) for d in documents),'additional pathways',len(output['programs']),'failed URLs',len(output['failures']),flush=True)

def safe_fetch(url):
    try:return url,fetch(url),None
    except Exception as exc:return url,'',type(exc).__name__

if __name__=='__main__':main()
