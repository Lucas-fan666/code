"""Resolve reviewed DOI pins; never substitute a search hit automatically."""
from pathlib import Path
import json,re,time,urllib.parse,urllib.request

ROOT=Path(__file__).resolve().parents[1]
PINS={
 'Friedkin1990':'10.1080/0022250X.1990.9990069',
 'DeGroot1974':'10.1080/01621459.1974.10480137',
 'Holme2012':'10.1016/j.physrep.2012.03.001',
 'Latane1981':'10.1037/0003-066X.36.4.343',
 'Battiston2021':'10.1038/s41567-021-01371-4',
 'Majhi2022':'10.1098/rsif.2022.0043',
 'Gilbert1959':'10.1214/aoms/1177706098',
 'Galton1907':'10.1038/075450a0',
 'Efferson2008':'10.1016/j.evolhumbehav.2007.08.003',
 'Couzin2011':'10.1126/science.1210280',
 'Silverman1986':'10.1007/978-1-4899-3324-9',
}

def main():
    out=ROOT/'reference_revision_20261210/pinned_metadata';out.mkdir(exist_ok=True)
    for key,doi in PINS.items():
        target=out/(key+'.json')
        if target.exists():continue
        req=urllib.request.Request('https://api.crossref.org/works/'+urllib.parse.quote(doi,safe='/'),headers={'User-Agent':'AcademicReferenceAudit/1.0'})
        try:
            with urllib.request.urlopen(req,timeout=20) as r:d=json.load(r)['message']
            target.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
            print(key,d.get('title'),d.get('published'),flush=True)
        except Exception as e:print(key,type(e).__name__,str(e)[:100],flush=True)
        time.sleep(.4)

if __name__=='__main__':main()
