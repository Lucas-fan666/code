"""One style for all main and SI figures; quantitative signs have one meaning."""
from pathlib import Path
import sys
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.colors import LinearSegmentedColormap,PowerNorm,TwoSlopeNorm
from matplotlib.lines import Line2D

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from figkit import style as SHARED
MM=1/25.4;DOUBLE=180*MM;SINGLE=85*MM
POS=SHARED.BLUE;NEG=SHARED.RED;BLACK=SHARED.INK;GRAY=SHARED.GREY;LIGHT=SHARED.LIGHT
D=SHARED.NET['D'];B=SHARED.NET['B'];C=SHARED.NET['C'];AMBER='#B68A38'
FAMILY={'d_ring':(D,'o','D'),'b_degree7':(B,'s','B'),'c_adaptive':(C,'^','C'),
        'small_world':(GRAY,'D','SW'),'sbm':(GRAY,'v','SBM'),'scale_free':(GRAY,'p','PA'),
        'high_school':(GRAY,'^','School'),'hospital':(GRAY,'X','Hospital')}
from network_names import label as network_label
FAMILY={k:(color,SHARED.NET_MK.get(label,marker),network_label(k)) for k,(color,marker,label) in FAMILY.items()}
SCHEME_COLORS={k:v['color'] for k,v in SHARED.METHOD.items()}
SCHEME_LINES={k:v['ls'] for k,v in SHARED.METHOD.items()}
SEQ=SHARED.DENS
DIV=SHARED.DIV

def setup():
    plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','Helvetica','Liberation Sans'],
        'font.size':7,'axes.labelsize':7,'axes.titlesize':7.5,'xtick.labelsize':6.3,'ytick.labelsize':6.3,
        'legend.fontsize':6.3,'axes.linewidth':.6,'xtick.major.width':.6,'ytick.major.width':.6,
        'xtick.major.size':2.6,'ytick.major.size':2.6,'axes.spines.top':False,'axes.spines.right':False,
        'axes.edgecolor':BLACK,'axes.labelcolor':BLACK,'text.color':BLACK,'xtick.color':BLACK,'ytick.color':BLACK,
        'axes.labelpad':2.5,'pdf.fonttype':42,'svg.fonttype':'none','savefig.facecolor':'white','figure.facecolor':'white',
        'mathtext.fontset':'dejavusans','lines.solid_capstyle':'round','axes.unicode_minus':True})

def panel(ax,letter,title):
    ax.text(-.14,1.075,letter,transform=ax.transAxes,fontweight='bold',fontsize=9.5,ha='left',va='bottom')
    ax.set_title(title,loc='left',fontweight='bold',pad=5)

def zero(ax,axis='x'):
    (ax.axvline if axis=='x' else ax.axhline)(0,color=GRAY,lw=.7,ls=(0,(2,2)),zorder=0)

def grid(ax,axis='y'):ax.grid(axis=axis,color='#E7EDF1',lw=.5,zorder=0);ax.set_axisbelow(True)

def ci(ax,x,y,low,high,*,marker='o',category=None,orientation='h',size=3.8):
    color=POS if x>=0 else NEG
    significant=(low>0 or high<0)
    if orientation=='v':
        color=POS if y>=0 else NEG
        ax.errorbar(x,y,yerr=[[y-low],[high-y]],fmt=marker,color=color,mfc=color if significant else 'white',
                    mec=color,ms=size,lw=1.0,capsize=1.8,zorder=5)
    else:
        ax.errorbar(x,y,xerr=[[x-low],[high-x]],fmt=marker,color=color,mfc=color if significant else 'white',
                    mec=color,ms=size,lw=1.0,capsize=1.8,zorder=5)

def symmetric(ax,axis='x',padding=1.15):
    lo,hi=(ax.get_xlim() if axis=='x' else ax.get_ylim());limit=max(abs(lo),abs(hi))*padding
    (ax.set_xlim if axis=='x' else ax.set_ylim)(-limit,limit)

def density(ax,field,*,vmax=None,xlim=(.25,.75),tmax=10):
    if vmax is None:vmax=float(np.quantile(field,.995))
    im=ax.imshow(field,origin='lower',extent=[0,1,-.25,20.25],aspect='auto',interpolation='nearest',
                 cmap=SEQ,norm=PowerNorm(.6,vmin=0,vmax=vmax),rasterized=True)
    ax.set_xlim(*xlim);ax.set_ylim(0,tmax);return im

def difference(ax,field,*,limit=None,xlim=(.25,.75),tmax=10):
    if limit is None:limit=float(np.quantile(abs(field),.995))
    limit=max(limit,1e-12)
    im=ax.imshow(field,origin='lower',extent=[0,1,-.25,20.25],aspect='auto',interpolation='nearest',
                 cmap=DIV,norm=TwoSlopeNorm(0,-limit,limit),rasterized=True)
    ax.set_xlim(*xlim);ax.set_ylim(0,tmax);return im

def colorbar(fig,im,ax,label,**kw):
    cb=fig.colorbar(im,ax=ax,pad=.02,fraction=.045,**kw);cb.set_label(label,fontsize=7)
    cb.ax.tick_params(labelsize=6.3,length=2);cb.outline.set_linewidth(.45);return cb

def marked_line(ax,value,axis='y',label=None):
    line=(ax.axhline if axis=='y' else ax.axvline)(value,color=BLACK,lw=.85,ls=(0,(3,2)))
    line.set_path_effects([pe.Stroke(linewidth=2.0,foreground='white'),pe.Normal()])
    if label:
        if axis=='y':t=ax.text(.98,value+.12,label,transform=ax.get_yaxis_transform(),ha='right',va='bottom',fontsize=6.6)
        else:t=ax.text(value,.96,label,transform=ax.get_xaxis_transform(),ha='left',va='top',fontsize=6.6)
        t.set_path_effects([pe.Stroke(linewidth=1.8,foreground='white'),pe.Normal()])

def save(fig,name,panels,metadata=None):
    from network_names import normalize_figure
    normalize_figure(fig)
    out=ROOT/'figures';out.mkdir(exist_ok=True)
    if name.startswith('FigS') and (ROOT/'data/supplement_map.json').exists():
        import re
        mapping=json.loads((ROOT/'data/supplement_map.json').read_text())['old_to_new']
        name=re.sub(r'^FigS(\d+)_',lambda m:'FigS'+str(mapping[m.group(1)])+'_',name)
    if name.startswith('Fig') and not name.startswith('FigS') and panels>6:raise RuntimeError('Main figure exceeds six panels')
    fig.savefig(out/f'{name}.pdf',bbox_inches='tight',pad_inches=.06)
    fig.savefig(out/f'{name}.png',bbox_inches='tight',pad_inches=.06,dpi=600)
    (out/f'{name}.json').write_text(json.dumps(dict(name=name,panels=panels,width_mm=180,
        requested_font='Arial/Helvetica',resolved_font='Liberation Sans (Arial-metric compatible)',
        font_pt=7,panel_letter_pt=9.5,density_norm='PowerNorm(0.6), 99.5 percentile',
        effect_palette='RdBu: positive blue, negative red; error effects displayed as negative delta MSE',
        numeric_source='analysis.sqlite::observations',**(metadata or {})),ensure_ascii=False,indent=2)+'\n')
    plt.close(fig)
