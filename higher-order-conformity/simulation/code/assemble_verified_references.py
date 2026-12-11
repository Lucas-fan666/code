"""Assemble the reviewed bibliography, keeping search candidates out of the paper."""
from pathlib import Path
import csv,html,json,re,sys
from verify_literature_metadata import ITEMS

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'reference_revision_20261210'

def field(body,name):
    m=re.search(r'\b'+name+r'\s*=\s*\{',body,re.I)
    if not m:return ''
    depth=1;i=m.end();j=i
    while depth:
        if body[j]=='{':depth+=1
        elif body[j]=='}':depth-=1
        j+=1
    return body[i:j-1]

def existing_records():
    text=(DIR/'baseline/references.bib').read_text();rows=[]
    for part in re.split(r'(?=@\w+\{)',text):
        m=re.match(r'@(\w+)\{([^,]+),',part)
        if m:rows.append(dict(key=m.group(2),entry_type=m.group(1),bibtex=part.strip(),title=field(part,'title'),
                             year=int(field(part,'year')),doi=field(part,'doi'),
                             source_url='https://doi.org/'+field(part,'doi') if field(part,'doi') else '',
                             verification='existing manuscript reference; publisher record retained',new=False))
    return rows

def clean(value):
    value=html.unescape(str(value));value=re.sub('<[^>]+>','',value)
    return value.replace('☆','').replace('&',r'\&').strip()

def from_metadata(key,expected_year,d):
    title=clean(d['title'][0]);date=d.get('published',d.get('issued',{})).get('date-parts',[[0]])
    year=(date[0][0] if date and date[0] else 0) or 0
    assert year==expected_year,(key,year,expected_year)
    assert d['type']=='journal-article',(key,d['type'])
    authors=[]
    for a in d['author']:
        family=a.get('family',a.get('name',''));given=a.get('given','')
        if family.isupper():family=family.title()
        if given.isupper():given=given.title()
        if key=='DeGroot1974':family='DeGroot'
        authors.append(clean(family)+(', '+clean(given) if given else ''))
    values=dict(author=' and '.join(authors),year=str(year),title=title,journal=clean(d['container-title'][0]),doi=d['DOI'])
    for a,b in [('volume','volume'),('issue','number')]:
        if d.get(a):values[b]=clean(d[a])
    pages=d.get('page',d.get('article-number'))
    if pages:values['pages']=clean(pages).replace('–','--').replace('-','--') if '--' not in clean(pages) else clean(pages)
    bib='@article{'+key+',\n'+',\n'.join('  '+a+'={'+v+'}' for a,v in values.items())+'\n}'
    return dict(key=key,entry_type='article',bibtex=bib,title=title,year=year,doi=d['DOI'],
                source_url='https://doi.org/'+d['DOI'],verification='title, authors, year, venue and DOI inspected in publisher-deposited Crossref metadata',new=True,metadata=d)

MANUAL={
 'Hegselmann2002':dict(entry_type='article',title='Opinion dynamics and bounded confidence: Models, analysis and simulation',year=2002,doi='',
 source_url='https://www.jasss.org/5/3/2.html',verification='original journal page and abstract inspected; no DOI added',
 bibtex='@article{Hegselmann2002,author={Hegselmann, Rainer and Krause, Ulrich},year={2002},title={Opinion dynamics and bounded confidence: Models, analysis and simulation},journal={Journal of Artificial Societies and Social Simulation},volume={5},number={3},pages={2},url={https://www.jasss.org/5/3/2.html}}'),
 'Luce1959':dict(entry_type='book',title='Individual Choice Behavior: A Theoretical Analysis',year=1959,doi='',
 source_url='https://onlinebooks.library.upenn.edu/webbin/book/lookupid?key=ha000580649',verification='original Wiley 1959 print edition checked against institutional catalogue; later reprint DOI not assigned to original edition',
 bibtex='@book{Luce1959,author={Luce, R. Duncan},year={1959},title={Individual Choice Behavior: A Theoretical Analysis},publisher={John Wiley and Sons},address={New York}}'),
 'Silverman1986':dict(entry_type='book',title='Density Estimation for Statistics and Data Analysis',year=1986,doi='',
 source_url='https://ned.ipac.caltech.edu/level5/March02/Silverman/Silver_contents.html',verification='1986 Chapman and Hall edition confirmed from hosted book; 2018 digital metadata not substituted for original publication year',
 bibtex='@book{Silverman1986,author={Silverman, Bernard W.},year={1986},title={Density Estimation for Statistics and Data Analysis},publisher={Chapman and Hall},address={London}}')
}

def main():
    accepted=DIR/'verified_references.json'
    if accepted.exists() and '--refresh' not in sys.argv:
        rows=json.loads(accepted.read_text())
        assert len(rows)==58 and len({r['key'] for r in rows})==58
        (ROOT/'latex/references.bib').write_text('\n\n'.join(r['bibtex'] for r in rows)+'\n')
        print('Exported 58 reviewed references; --refresh rebuilds from locally fetched metadata.')
        return
    rows=existing_records()
    for key,year,_ in ITEMS:
        if key=='Couzin2011':continue  # Unbiased uninformed agents differ from this paper's biased group.
        if key in MANUAL:
            row=dict(key=key,new=True,**MANUAL[key])
        else:
            pin=DIR/'pinned_metadata'/(key+'.json')
            if pin.exists():d=json.loads(pin.read_text())
            else:
                rec=json.loads((DIR/'metadata_cache'/(key+'.json')).read_text())
                c=rec['candidates'][0];assert c['similarity']>.99 and c['year']==year,(key,c['title'])
                d=c['metadata']
            row=from_metadata(key,year,d)
        rows.append(row)
    assert len(rows)==58 and len({r['key'] for r in rows})==58
    for row in rows:
        title=field(row['bibtex'],'title')
        protected=title
        for word in ['RFID','Gillespie','Deffuant','DeGroot']:
            protected=re.sub(r'(?<![A-Za-z{])'+word+r'(?![A-Za-z}])',lambda m:'{'+m.group(0)+'}',protected)
        row['bibtex']=row['bibtex'].replace('title={'+title+'}','title={'+protected+'}',1)
    dois=[r['doi'].lower() for r in rows if r['doi']];assert len(dois)==len(set(dois))
    (ROOT/'latex/references.bib').write_text('\n\n'.join(r['bibtex'] for r in rows)+'\n')
    (DIR/'verified_references.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
    with (DIR/'参考文献核对表.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['key','year','entry_type','title','doi','source_url','verification','new']);w.writeheader()
        w.writerows({k:r[k] for k in w.fieldnames} for r in rows)
    print('References:',len(rows),'journal articles:',sum(r['entry_type']=='article' for r in rows),'new:',sum(r['new'] for r in rows))

if __name__=='__main__':main()
