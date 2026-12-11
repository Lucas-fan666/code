"""New focused diagnostic panels, reading only the canonical numeric long table."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from style import *
from store import Store

def S13(s):
 fig,axs=plt.subplots(3,2,figsize=(DOUBLE,7.25),layout='constrained');a,b,c,d,e,f=axs.ravel()
 cols={300:GRAY,1000:AMBER,2000:D}
 for ax,T,letter in [(a,20,'a'),(b,80,'b')]:
  panel(ax,letter,f'M2: wisdom gain at T = {T}')
  for n in [300,1000,2000]:
   z=s.get('probe_estimate',n=n,gamma=2,time=T,metric='relative_wisdom_gain_pct').sort_values('noise_ratio')
   ax.fill_between(z.noise_ratio,z.ci_low,z.ci_high,color=cols[n],alpha=.13,lw=0);ax.plot(z.noise_ratio,z.value,color=cols[n],lw=1.2,marker='o',ms=2.8,label=str(n))
  zero(ax,'y');ax.set_xlabel('Noise ratio');ax.set_ylabel('Relative wisdom gain (%)');ax.legend(frameon=False,title='N',ncol=3,fontsize=6,title_fontsize=6)
 panel(c,'c','Boundary across size and horizon')
 panel(d,'d','No sustained sharpening with size')
 for n in [300,1000,2000]:
  for gamma,ls in [(0,'--'),(2,'-')]:
   z=s.get('probe_crossover',n=n,gamma=gamma,metric='risk_crossover').sort_values('time')
   c.errorbar(z.time,z.value,yerr=[z.value-z.ci_low,z.ci_high-z.value],color=cols[n],ls=ls,lw=1,marker='o',ms=2.8,elinewidth=.7,label=f'{n}, M{gamma}')
 for T,mk in [(20,'o'),(80,'s')]:
  for gamma,ls in [(0,'--'),(2,'-')]:
   z=s.get('probe_crossover',gamma=gamma,time=T,metric='local_slope').sort_values('n')
   d.errorbar(z.n,z.value,yerr=[z.value-z.ci_low,z.ci_high-z.value],color=D if gamma==2 else GRAY,ls=ls,marker=mk,ms=3,lw=1,elinewidth=.7,label=f'M{gamma}, T = {T}')
 c.set_xlabel('Observation horizon, T');c.set_ylabel('Interpolated boundary');c.set_xticks([20,40,80]);c.legend(frameon=False,ncol=2,fontsize=5.8)
 d.set_xlabel('Number of nodes, N');d.set_ylabel('|d gain / d log(noise ratio)|');d.set_xticks([300,1000,2000]);d.legend(frameon=False,fontsize=5.8,ncol=2)
 panel(e,'e','Sign-aligned terminal distributions')
 for n in [300,2000]:
  z=s.get('probe_task',n=n,gamma=2,time=80,noise_ratio=1.8,metric='aligned_mean')
  e.hist(.5+z.value,bins=np.linspace(.50,.67,20),density=True,histtype='step',lw=1.3,color=cols[n],label=f'N = {n}')
 e.axvline(.5,color=GRAY,lw=.7,ls=':');e.set_xlabel('Aligned terminal mean');e.set_ylabel('Task density');e.legend(frameon=False,fontsize=6)
 panel(f,'f','Risk change: drift plus jump budget')
 cols2={'delta_mse':BLACK,'drift_budget':D,'jump_budget':AMBER};marks={'delta_mse':'o','drift_budget':'s','jump_budget':'^'}
 for i,r in enumerate([1.4,1.8,2.2]):
  for metric,off in [('delta_mse',-.13),('drift_budget',0),('jump_budget',.13)]:
   z=s.one('probe_estimate',n=2000,gamma=2,time=80,noise_ratio=r,metric=metric)
   f.errorbar(i+off,z.value*1e3,yerr=[[(z.value-z.ci_low)*1e3],[(z.ci_high-z.value)*1e3]],color=cols2[metric],marker=marks[metric],ms=3.5,lw=.9,ls='')
 zero(f,'y');f.set_xticks(range(3),['1.4','1.8','2.2']);f.set_xlabel('Noise ratio (N = 2000, M2, T = 80)');f.set_ylabel(r'Risk contribution (×$10^{-3}$)')
 f.legend(handles=[Line2D([],[],color=cols2[k],marker=marks[k],ls='',label=v) for k,v in [('delta_mse','Observed change'),('drift_budget','Drift contribution'),('jump_budget','Jump contribution')]],fontsize=5.7,frameon=False,loc='upper left')
 save(fig,'FigS13_boundary_diagnostics',6,dict(trajectories=10800,independent_networks_per_size=10,checkpoints='same trajectory: T20/40/80',risk_identity='expectation; compensator estimated by conditional-reference event-mark sums'))

if __name__=='__main__':setup();S13(Store())
