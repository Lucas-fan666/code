"""Presentation-only network names. Scientific IDs and random-stream keys stay fixed."""
import re

NAMES={'d_ring':'RING','b_degree7':'ER-CC','small_world':'SW-CC','sbm':'SBM-CC',
       'scale_free':'PA-CC','c_adaptive':'AR','b_p20':'ER-CC-dense','c_p20':'AR-dense',
       'high_school':'HS','hospital':'HOSP','d_matched':'MATCH'}

def label(profile):return NAMES.get(profile,profile)

def display_text(value):
    s=str(value)
    for old,new in sorted(NAMES.items(),key=lambda v:-len(v[0])):
        s=re.sub(r'(?<![A-Za-z0-9_])'+re.escape(old)+r'(?![A-Za-z0-9_])',new,s)
    exact={'D':'RING','B':'ER-CC','C':'AR','SW':'SW-CC','SBM':'SBM-CC','PA':'PA-CC',
        'School':'HS','High school':'HS','High School':'HS','Hospital':'HOSP',
        'D ring':'RING','D Ring':'RING','D matched':'MATCH','B degree-matched':'ER-CC',
        'Small-world':'SW-CC','Pref. attachment':'PA-CC','Face list A':'MATCH-A','Face list B':'MATCH-B'}
    if s in exact:return exact[s]
    s=re.sub(r'^(D|B|C)(?=\s*[·×])',lambda m:{'D':'RING','B':'ER-CC','C':'AR'}[m.group(1)],s)
    s=s.replace('Face B − face A','MATCH-B − MATCH-A')
    s=s.replace('D/B','RING/ER-CC').replace('Face A → face B','MATCH-A → MATCH-B')
    s=re.sub(r'^D\s*:\s*','RING: ',s);s=re.sub(r'^B\s*:\s*','ER-CC: ',s)
    s=re.sub(r'^C\s*:\s*directed dense','AR-dense: frozen versus rewired',s)
    s=re.sub(r'^C\s*:\s*','AR: ',s)
    s=re.sub(r'^(D|B)(?=,\s*q\s*=)',lambda m:'RING' if m.group(1)=='D' else 'ER-CC',s)
    return s

def normalize_figure(fig):
    from matplotlib.text import Text
    for item in fig.findobj(Text):
        old=item.get_text();new=display_text(old)
        if old!=new:item.set_text(new)
