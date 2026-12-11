"""Main temporal figure and complementary, non-demo supplementary figures."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
ROOT=Path(__file__).resolve().parents[1];DATA=ROOT/'data';OUT=ROOT/'figures';OUT.mkdir(exist_ok=True)
MM=1/25.4;BLUE='#2166AC';RED='#B2182B';INK='#263641';GRAY='#7B858C'
NET={'d_ring':('#1B6F6A','o','RING'),'b_degree7':('#C4742B','s','ER-CC'),'high_school':('#1B6F6A','^','HS'),'hospital':('#C4742B','D','HOSP')}
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','Helvetica','Liberation Sans'],
 'font.size':7,'axes.labelsize':7,'axes.titlesize':7.4,'xtick.labelsize':6.4,'ytick.labelsize':6.4,'legend.fontsize':6,
 'axes.linewidth':.65,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,
 'savefig.facecolor':'white','text.color':INK,'axes.labelcolor':INK,'axes.edgecolor':INK})
def panel(ax,letter,title):
 ax.text(-.15,1.09,letter,transform=ax.transAxes,fontweight='bold',fontsize=9.5);ax.set_title(title,loc='left',fontweight='bold',pad=6)
 ax.grid(axis='y',lw=.5,color='#E7EDF1');ax.set_axisbelow(True)
def zero(ax):ax.axhline(0,color=GRAY,lw=.6,ls=(0,(3,3)))
def band(ax,x,y,lo,hi,color,ls='-',label=None,lw=1.15,alpha=.09):
 ax.fill_between(x,lo,hi,color=color,alpha=alpha,lw=0);ax.plot(x,y,color=color,ls=ls,lw=lw,label=label)
def curve(ax,q,color,ls='-',label=None,alpha=.09):
 q=q.sort_values('time');band(ax,q.time.to_numpy(),q.value.to_numpy(),q.ci_low.to_numpy(),q.ci_high.to_numpy(),color,ls,label,alpha=alpha)
def save(fig,name):
 fig.savefig(OUT/(name+'.pdf'),bbox_inches='tight',pad_inches=.055);fig.savefig(OUT/(name+'.png'),dpi=600,bbox_inches='tight',pad_inches=.055);plt.close(fig)

def main_figure():
 c=pd.read_csv(DATA/'curves.csv.gz');b=pd.read_csv(DATA/'boundaries.csv');i=pd.read_csv(DATA/'initial_boundaries.csv');p=pd.read_csv(DATA/'path_split.csv')
 fig,axs=plt.subplots(3,2,figsize=(180*MM,168*MM));fig.subplots_adjust(left=.105,right=.985,bottom=.09,top=.95,hspace=.68,wspace=.35)
 colors={1.4:BLUE,1.6:'#6A9BC3',1.8:GRAY,2.:'#D78A93',2.2:RED}
 for ax,f,letter in zip(axs[0],['d_ring','b_degree7'],['a','b']):
  panel(ax,letter,NET[f][2]+': gains form during discussion')
  for ratio,color in colors.items():
   q=c[(c.profile==f)&(c.scheme=='M2')&(c.noise_ratio==ratio)&(c.metric=='relative_gain_pct')&(c.time<=20)]
   curve(ax,q,color,label=f'{ratio:.1f}')
  zero(ax);ax.set(xlabel='Discussion time',ylabel='Wisdom gain / initial risk (%)',xlim=(0,20),ylim=(-9,9))
  ax.legend(title=r'$r_\sigma=\sigma_I/\sigma_B$',ncol=5,frameon=False,loc='upper center',bbox_to_anchor=(.5,-.28),handlelength=1.3,columnspacing=.8,title_fontsize=6)
 ax=axs[1,0];panel(ax,'c','The benefit boundary evolves with time')
 for f in ['d_ring','b_degree7']:
  color,marker,label=NET[f];q=b[(b.profile==f)&(b.scheme=='M2')].sort_values('time');r=i[(i.profile==f)&(i.scheme=='M2')].iloc[0]
  band(ax,q.time.to_numpy(),q.value.to_numpy(),q.ci_low.to_numpy(),q.ci_high.to_numpy(),color,label=label)
  ax.scatter(q.time,q.value,s=12,color=color,marker=marker,zorder=3)
  ax.errorbar(.3,r.value,yerr=[[r.value-r.ci_low],[r.ci_high-r.value]],fmt=marker,color=color,mfc='white',ms=3.8,capsize=2)
 ax.set_xscale('log');ax.set(xlabel='Discussion horizon (0+: initial-rate criterion)',ylabel=r'Boundary $r_\sigma^*$',xlim=(.24,100),ylim=(1.6,1.96),xticks=[.3,1,2,5,10,20,40,80],xticklabels=['0+','1','2','5','10','20','40','80']);ax.legend(frameon=False,loc='lower right')
 ax=axs[1,1];panel(ax,'d','Influence reallocation near the boundary')
 for f in ['d_ring','b_degree7']:
  color,marker,label=NET[f];q=c[(c.profile==f)&(c.scheme=='M2')&(c.noise_ratio==1.8)&(c.metric=='biased_weight')&(c.time<=20)].copy()
  q[['value','ci_low','ci_high']]*=100;curve(ax,q,color,label=label)
 ax.axhline(40,color=GRAY,lw=.6,ls=(0,(3,3)));ax.set(xlabel='Discussion time',ylabel='Biased-group path weight (%)',xlim=(0,20),ylim=(38.7,40.25));ax.legend(frameon=False,loc='upper right')
 ax=axs[2,0];panel(ax,'e','How recovery is assembled (RING)')
 for metric,col,ls,label in [('between_gain_pct',BLUE,'-','Between-group'),('cross_informed_gain_pct',RED,'-','Informed cross term'),('cross_biased_gain_pct',BLUE,'--','Biased cross term'),('within_gain_pct',RED,':','Within-group'),('relative_gain_pct',INK,'-','Total gain')]:
  q=c[(c.profile=='d_ring')&(c.scheme=='M2')&(c.noise_ratio==1.8)&(c.metric==metric)&(c.time<=20)]
  ax.plot(q.time,q.value,color=col,ls=ls,lw=1.4 if metric=='relative_gain_pct' else 1,label=label)
 zero(ax);ax.set(xlabel='Discussion time',ylabel='Contribution to wisdom gain (%)',xlim=(0,20),ylim=(-6.4,5.8));ax.legend(frameon=False,ncol=3,loc='upper center',bbox_to_anchor=(.5,-.28),columnspacing=.8,handlelength=1.6)
 ax=axs[2,1];panel(ax,'f','Resolving the high-noise cost')
 metrics=['between_risk_change','cross_informed_change','cross_biased_change','within_risk_change']
 for offset,f in zip([-.13,.13],['d_ring','b_degree7']):
  q=p[p.profile==f].set_index('metric').loc[metrics];y=-q.value.to_numpy();lo=-q.ci_high.to_numpy();hi=-q.ci_low.to_numpy()
  for j in range(4):
   color=BLUE if y[j]>0 else RED;marker=NET[f][1]
   ax.errorbar(j+offset,y[j],yerr=[[y[j]-lo[j]],[hi[j]-y[j]]],fmt=marker,color=color,mfc=color if f=='d_ring' else 'white',ms=4,capsize=2)
 zero(ax);ax.set(xticks=range(4),xticklabels=['Between\ngroups','Informed\ncross term','Biased\ncross term','Within\ngroups'],ylabel='Contribution to wisdom gain (%)',ylim=(-25.7,5))
 ax.legend(handles=[Line2D([],[],marker='o',color=INK,ls='',label='RING'),Line2D([],[],marker='s',color=INK,mfc='white',ls='',label='ER-CC')],frameon=False,loc='lower right',ncol=2,columnspacing=.8)
 save(fig,'Fig6_temporal_gains')

def comparison_figure():
 s=pd.read_csv(DATA/'summary.csv');con=pd.read_csv(DATA/'contact_gains.csv')
 fig,axs=plt.subplots(2,2,figsize=(180*MM,116*MM));fig.subplots_adjust(left=.1,right=.985,bottom=.12,top=.93,hspace=.6,wspace=.33)
 for ax,f,letter in zip(axs.ravel(),NET,['a','b','c','d']):
  panel(ax,letter,NET[f][2]+': pairwise and higher-order gains')
  qsource=con if f in ['high_school','hospital'] else s
  for scheme,ls in [('P*',':'),('M0','--'),('M2','-')]:
   if f in ['d_ring','b_degree7']:
    # Every scheme is available in the curve table at T=20.
    c=pd.read_csv(DATA/'curves.csv.gz');q=c[(c.profile==f)&(c.time==20)&(c.scheme==scheme)&(c.metric=='relative_gain_pct')&(c.noise_ratio<=2.2)].sort_values('noise_ratio')
   else:q=qsource[(qsource.profile==f)&(qsource.scheme==scheme)&(qsource.noise_ratio<=2.2)].sort_values('noise_ratio')
   x=q.noise_ratio.to_numpy();y=q.value.to_numpy();lo=q.ci_low.to_numpy();hi=q.ci_high.to_numpy()
   xx=np.linspace(x.min(),x.max(),301);yy=np.interp(xx,x,y)
   ax.plot(xx,np.where(yy>=0,yy,np.nan),color=BLUE,ls=ls,lw=1.2)
   ax.plot(xx,np.where(yy<=0,yy,np.nan),color=RED,ls=ls,lw=1.2)
   if scheme=='M2':
    ax.fill_between(x,np.maximum(lo,0),np.maximum(hi,0),color=BLUE,alpha=.08,lw=0)
    ax.fill_between(x,np.minimum(lo,0),np.minimum(hi,0),color=RED,alpha=.08,lw=0)
  zero(ax);ax.set(xlabel=r'Noise ratio $r_\sigma=\sigma_I/\sigma_B$',ylabel='Wisdom gain / initial risk (%)',xlim=(1.4,2.2))
  ax.legend(handles=[Line2D([],[],color=INK,ls=ls,label=name) for name,ls in [('P*',':'),('M0','--'),('M2','-')]],frameon=False,loc='lower left',ncol=3,handlelength=2)
 save(fig,'FigS14_pairwise_and_contact_boundaries')

def mechanism_figure():
 c=pd.read_csv(DATA/'curves.csv.gz');ref=pd.read_csv(DATA/'reference_windows.csv');ci=pd.read_csv(DATA/'interval_sensitivity.csv')
 fig,axs=plt.subplots(2,2,figsize=(180*MM,117*MM));fig.subplots_adjust(left=.105,right=.985,bottom=.12,top=.93,hspace=.6,wspace=.35)
 ax=axs[0,0];panel(ax,'a','Reference advantage by discussion window')
 for offset,f in zip([-.06,.06],['d_ring','b_degree7']):
  color,marker,label=NET[f];q=ref[(ref.profile==f)&(ref.layer=='face')].sort_values('start').iloc[:4]
  ax.errorbar(np.arange(4)+offset,q.excess*100,yerr=[(q.excess-q.ci_low)*100,(q.ci_high-q.excess)*100],fmt=marker,color=color,ls='-',ms=3,capsize=2,label=label)
 zero(ax);ax.set(xticks=range(4),xticklabels=['0–2','2–5','5–10','10–20'],xlabel='Discussion window',ylabel='Biased reference excess (pp)');ax.legend(frameon=False,loc='lower right')
 ax=axs[0,1];panel(ax,'b','Dispersion of initial information groups')
 for f in ['d_ring','b_degree7']:
  color,marker,label=NET[f];q=c[(c.profile==f)&(c.scheme=='M2')&(c.noise_ratio==1.8)&(c.metric=='initial_group_sd_ratio')&(c.time<=20)]
  curve(ax,q,color,label=label)
 ax.axhline(1,color=GRAY,lw=.6,ls=(0,(3,3)));ax.set(xlabel='Discussion time',ylabel='SD ratio of current opinions (I/B)',xlim=(0,20));ax.legend(frameon=False)
 ax=axs[1,0];panel(ax,'c','A range-dependent jump bound')
 for f,ls in [('d_ring','-'),('b_degree7','--')]:
  for metric,color,label in [('range_bound_pct',GRAY,'Range bound'),('jump_gain_pct',RED,'Jump magnitude')]:
   q=c[(c.profile==f)&(c.scheme=='M2')&(c.noise_ratio==1.8)&(c.metric==metric)&(c.time<=20)]
   y=q.value.to_numpy() if metric=='range_bound_pct' else -q.value.to_numpy()
   ax.plot(q.time,y,color=color,ls=ls,lw=1.1,label=NET[f][2]+' '+label)
 ax.set(xlabel='Discussion time',ylabel='Budget / initial risk (%)',xlim=(0,20));ax.legend(frameon=False,fontsize=5.8)
 ax=axs[1,1];panel(ax,'d','Paired interval sensitivity')
 for y,f in enumerate(['d_ring','b_degree7']):
  q=ci[ci.profile==f].iloc[0];color,marker,label=NET[f]
  ax.errorbar(q.value,y-.08,xerr=[[q.value-q.bootstrap_low],[q.bootstrap_high-q.value]],fmt=marker,color=color,ms=4,capsize=2)
  ax.errorbar(q.value,y+.08,xerr=[[q.value-q.t_ci_low],[q.t_ci_high-q.value]],fmt=marker,color=GRAY,mfc='white',ms=4,capsize=2)
 ax.axvline(0,color=GRAY,lw=.6,ls=(0,(3,3)));ax.set(yticks=[0,1],yticklabels=['RING','ER-CC'],xlabel='Gain recovery from t=2 to 20 (pp)')
 ax.legend(handles=[Line2D([],[],color=INK,marker='o',ls='',label='Bootstrap'),Line2D([],[],color=GRAY,marker='o',mfc='white',ls='',label='Paired t')],frameon=False,loc='center right',bbox_to_anchor=(1,.5))
 save(fig,'FigS15_reference_and_risk_checks')

if __name__=='__main__':main_figure();comparison_figure();mechanism_figure()
