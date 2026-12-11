"""Fetch publisher-deposited Crossref metadata for a curated reference list."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import difflib,json,re,time,unicodedata,urllib.parse,urllib.request

ROOT=Path(__file__).resolve().parents[1]
ITEMS=[
('DeGroot1974',1974,'Reaching a consensus'),
('Friedkin1990',1990,'Social influence and opinions'),
('Deffuant2000',2000,'Mixing beliefs among interacting agents'),
('Hegselmann2002',2002,'Opinion dynamics and bounded confidence models analysis and simulation'),
('Castellano2009',2009,'Statistical physics of social dynamics'),
('Henrich1998',1998,'The evolution of conformist transmission and the emergence of between-group differences'),
('Efferson2008',2008,'Conformists and mavericks the empirics of frequency-dependent cultural transmission'),
('Deutsch1955',1955,'A study of normative and informational social influences upon individual judgment'),
('Asch1956',1956,'Studies of independence and conformity I A minority of one against a unanimous majority'),
('Latane1981',1981,'The psychology of social impact'),
('Luce1959',1959,'Individual choice behavior a theoretical analysis'),
('Gillespie1977',1977,'Exact stochastic simulation of coupled chemical reactions'),
('Holme2012',2012,'Temporal networks'),
('Masuda2018',2018,'A Gillespie algorithm for non-Markovian stochastic processes'),
('Gilbert1959',1959,'Random graphs'),
('Watts1998',1998,'Collective dynamics of small-world networks'),
('Newman1999',1999,'Renormalization group analysis of the small-world network model'),
('Barabasi1999',1999,'Emergence of scaling in random networks'),
('Holland1983',1983,'Stochastic blockmodels First steps'),
('Battiston2020',2020,'Networks beyond pairwise interactions Structure and dynamics'),
('Battiston2021',2021,'The physics of higher-order interactions in complex systems'),
('Benson2016',2016,'Higher-order organization of complex networks'),
('Majhi2022',2022,'Dynamics on higher-order networks A review'),
('Galton1907',1907,'Vox populi'),
('Hong2004',2004,'Groups of diverse problem solvers can outperform groups of high-ability problem solvers'),
('Larrick2006',2006,'Intuitions about combining opinions Misappreciation of the averaging principle'),
('DavisStober2014',2014,'When is a crowd wise'),
('Moussaid2013',2013,'Social influence and the collective dynamics of opinion formation'),
('Madirolas2015',2015,'Improving collective estimations using resistance to social influence'),
('Jayles2017',2017,'How social information can improve estimation accuracy in human groups'),
('Kao2014',2014,'Decision accuracy in complex environments is often maximized by small group sizes'),
('Couzin2011',2011,'Uninformed individuals promote democratic consensus in animal groups'),
('Becker2019',2019,'The wisdom of partisan crowds'),
('Centola2018',2018,'Experimental evidence for tipping points in social convention'),
('Centola2007',2007,'Complex contagions and the weakness of long ties'),
('Centola2010',2010,'The spread of behavior in an online social network experiment'),
('Cattuto2010',2010,'Dynamics of person-to-person interactions from distributed RFID sensor networks'),
('Efron1979',1979,'Bootstrap methods Another look at the jackknife'),
('Owen2007',2007,'The pigeonhole bootstrap'),
('Silverman1986',1986,'Density estimation for statistics and data analysis'),
]

def norm(t):
    t=unicodedata.normalize('NFKD',t.lower())
    return re.sub(r'[^a-z0-9]','',t)

def get(url):
    req=urllib.request.Request(url,headers={'User-Agent':'ManuscriptBibliographyAudit/1.0 (local academic editorial check)'})
    for retry in range(3):
        try:
            with urllib.request.urlopen(req,timeout=25) as r:return json.load(r)
        except Exception:
            if retry==2:raise
            time.sleep(1+retry)

def job(item):
    key,year,title=item
    cache=ROOT/'reference_revision_20261210/metadata_cache';cache.mkdir(exist_ok=True)
    target=cache/(key+'.json')
    if target.exists():return json.loads(target.read_text())
    q=urllib.parse.urlencode({'query.bibliographic':title,'rows':4})
    data=get('https://api.crossref.org/works?'+q)['message']['items']
    candidates=[]
    for d in data:
        actual=d.get('title',[''])[0]
        dates=d.get('published',d.get('issued',{})).get('date-parts',[[0]])
        issued=(dates[0][0] if dates and dates[0] else 0) or 0
        similarity=difflib.SequenceMatcher(None,norm(title),norm(actual)).ratio()
        score=similarity+(0.10 if issued==year else -.04*min(abs(issued-year),5))
        candidates.append(dict(similarity=similarity,score=score,title=actual,year=issued,doi=d.get('DOI'),metadata=d))
    candidates.sort(key=lambda a:a['score'],reverse=True)
    record=dict(key=key,requested_year=year,requested_title=title,candidates=candidates,checked_at='2026-12-10',source='publisher-deposited Crossref metadata; candidates require review')
    target.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
    return record

def main():
    out=ROOT/'reference_revision_20261210';out.mkdir(exist_ok=True)
    result=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for f in as_completed([pool.submit(job,item) for item in ITEMS]):
            result.append(f.result())
    result.sort(key=lambda d:[x[0] for x in ITEMS].index(d['key']))
    (out/'crossref_candidates.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    for d in result:
        top=d['candidates'][0]
        print(d['key'],round(top['similarity'],3),top['year'],top['doi'],top['title'])

if __name__=='__main__':main()
