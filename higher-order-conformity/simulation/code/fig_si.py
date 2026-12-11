"""Twelve SI figures, all read from the shared scalar long table."""
import argparse
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from style import *
from store import Store,interval_curve
from fig_teacher_diagnostics import S13
from fig_main import effect,cohort_for,mode,SHAPES,PROFILES,NETS

def boot_mean(v):
    v=np.asarray(v,dtype=float);v=v[np.isfinite(v)]
    ix=np.random.default_rng(20261125).integers(len(v),size=(4000,len(v)))
    lo,hi=np.quantile(v[ix].mean(axis=1),[.025,.975]);return v.mean(),lo,hi

def S1(s):
    fig,axs=plt.subplots(2,2,figsize=(DOUBLE,5.5),layout='constrained');a,b,c,d=axs.ravel()
    panel(a,'a','Matched grouping: paired weight change')
    labels=[]
    for y,(layout,sc) in enumerate([('aligned','M0'),('aligned','M2'),('shuffled','M0'),('shuffled','M2')]):
        r=s.one('effect',cohort='matched30',condition=layout,scheme=sc,metric='high_weight_B-A')
        ci(a,r.value*100,y,r.ci_low*100,r.ci_high*100);labels.append(layout+', '+sc)
    a.set_yticks(range(4),labels);a.set_xlabel('MATCH-B − MATCH-A (percentage points)');zero(a);symmetric(a)
    panel(b,'b','D: bandwidth and support')
    u=s.units('detector_sensitivity',profile='d_ring',beta=1.25)
    mat=u.groupby(['scheme','h']).coexistence_time.mean().unstack('h').reindex(['M0','M2'])
    im=b.imshow(mat.to_numpy(),cmap=SEQ,norm=PowerNorm(.6,vmin=0,vmax=float(mat.max().max())),aspect='auto')
    for i in range(2):
        for j in range(3):b.text(j,i,f'{mat.iloc[i,j]:.2f}',ha='center',va='center',fontsize=7,color='white' if mat.iloc[i,j]>mat.max().max()*.65 else BLACK)
    b.set_xticks(range(3),[f'{x:.3f}' for x in mat.columns]);b.set_yticks([0,1],['M0','M2']);b.set_xlabel('KDE bandwidth');colorbar(fig,im,b,'Cumulative L')
    panel(c,'c','Support increment across bandwidths')
    for profile in PROFILES:
        col,mk,label=FAMILY[profile];u=s.units('detector_sensitivity',profile=profile,beta=1.25)
        xs=[];ys=[]
        for bw,g in u.groupby('h'):
            p=g.pivot(index='network_id',columns='scheme',values='coexistence_time');m,l,h=boot_mean(p.M2-p.M0)
            ci(c,bw,m,l,h,orientation='v',marker=mk);xs.append(bw);ys.append(m)
        c.plot(xs,ys,color=col,lw=.9,label=label)
    c.set_xlabel('KDE bandwidth');c.set_ylabel('M2 − M0: ΔL');c.set_xticks([.02,.025,.03]);c.legend(frameon=False);grid(c)
    panel(d,'d','Horizon and directed displacement')
    for profile in PROFILES:
        x=s.get('curve',cohort='primary30',profile=profile,shape='skewed',scheme='M2',metric='mean')
        y=s.get('curve',cohort='primary30',profile=profile,shape='skewed',scheme='M0',metric='mean')
        p=x.merge(y,on=['network_id','time'],suffixes=('_t','_b'));p['value']=-(p.value_t-p.value_b)
        t,m,l,h=interval_curve(p[['network_id','time','value']]);col,mk,label=FAMILY[profile]
        d.fill_between(t,l*1e3,h*1e3,color=col,alpha=.12,lw=0);d.plot(t,m*1e3,color=col,lw=1.2,label=label)
    d.set_xlim(0,20);d.set_xlabel('t (expected participations per person)');d.set_ylabel(r'Extra directed shift (×$10^{-3}$)');d.legend(frameon=False);grid(d)
    save(fig,'FigS1_grouping_bandwidth_horizon',4)

def S2(s):
    fig,axs=plt.subplots(2,5,figsize=(DOUBLE,4.7),layout='constrained')
    for row,profile in enumerate(PROFILES):
        for col,scheme0 in enumerate(['P','P*','M0','M1','M2']):
            ax=axs[row,col];field=s.field('single_density',cohort='primary30',profile=profile,shape='bimodal',scheme=scheme0)
            im=density(ax,field,xlim=(.2,.8),vmax=np.quantile(field,.995));panel(ax,chr(97+row*5+col),FAMILY[profile][2]+': '+scheme0)
            ax.set_xlabel('Opinion, x');ax.set_xticks([.3,.5,.7]);colorbar(fig,im,ax,'Density')
            if col==0:ax.set_ylabel('t (expected participations per person)')
            else:ax.set_yticklabels([])
    save(fig,'FigS2_single_trajectories',10,{'normalization':'99.5th percentile separately in every panel','example':'prespecified network 0, task 0'})

def S3(s):
    fig,axs=plt.subplots(4,4,figsize=(DOUBLE,7.5),layout='constrained')
    specs=[('skewed','d_ring'),('skewed','b_degree7'),('asymmetric_bimodal','d_ring'),('asymmetric_bimodal','b_degree7')]
    arrays=[]
    for shape0,profile in specs:
        fs={sc:s.field(cohort='primary30',profile=profile,shape=shape0,scheme=sc) for sc in ['M2','M0','Random','SupportOnly']}
        arrays.append([fs['M2'],fs['M0']-fs['Random'],fs['M2']-fs['M0'],fs['M2']-fs['Random']])
    for row in range(4):
        lim=np.quantile(np.concatenate([abs(a[row]).ravel() for a in arrays]),.995)
        for col,(shape0,profile) in enumerate(specs):
            ax=axs[row,col];field=arrays[col][row]
            im=density(ax,field,vmax=lim,xlim=(.2,.8),tmax=20) if row==0 else difference(ax,field,limit=lim,xlim=(.2,.8),tmax=20)
            panel(ax,chr(97+row*4+col),('Skewed' if shape0=='skewed' else 'Unequal')+', '+FAMILY[profile][2] if row==0 else '')
            if col==0:ax.set_ylabel(['M2 density','M0 − random','M2 − M0','M2 − random'][row]+'\nt')
            else:ax.set_yticklabels([])
            if row==3:ax.set_xlabel('Opinion, x')
            else:ax.set_xticklabels([])
        colorbar(fig,im,axs[row,:].tolist(),'Density' if row==0 else 'Δ density',shrink=.85)
    save(fig,'FigS3_full_fields_and_components',16)

def S4(s):
    fig=plt.figure(figsize=(DOUBLE,5.4),layout='constrained');gs=fig.add_gridspec(2,2,height_ratios=[.7,1.])
    a=fig.add_subplot(gs[0,0]);b=fig.add_subplot(gs[1,:]);c=fig.add_subplot(gs[0,1])
    panel(a,'a','Accepted Poisson events')
    pair=s.get('clock',metric='pair').time.to_numpy();face=s.get('clock',metric='face').time.to_numpy()
    a.eventplot([pair[pair<=1],face[face<=1]],lineoffsets=[1,0],linelengths=.6,linewidths=.55,colors=[GRAY,D])
    a.set_yticks([0,1],['Faces','Edges']);a.set_xlim(0,1);a.set_ylim(-.6,1.6);a.set_xlabel('t (expected participations per person)')
    panel(c,'c','Cumulative participation budget')
    times=np.sort(np.r_[0,pair,face,20]);p=np.searchsorted(pair,times,side='right')*2/300;f=np.searchsorted(face,times,side='right')*3/300
    c.fill_between(times,0,p,color=GRAY,alpha=.2);c.fill_between(times,p,p+f,color=D,alpha=.18)
    c.plot(times,p+f,color=BLACK,lw=1,label='Observed total');c.plot([0,20],[0,20],ls='--',color=GRAY,lw=.8,label='Expected total')
    c.set_xlim(0,20);c.set_xlabel('t (expected participations per person)');c.set_ylabel('Participations per person');c.legend(frameon=False,fontsize=7.0)
    panel(b,'b','Extra participant changes reference odds')
    data=s.get('odds');p=data.pivot(index='gamma',columns='x',values='value').sort_index().sort_index(axis=1)
    lim=abs(p.to_numpy()).max();im=b.pcolormesh(p.columns,p.index,p.to_numpy(),cmap=DIV,norm=TwoSlopeNorm(0,-lim,lim),shading='nearest',rasterized=True)
    b.contour(p.columns,p.index,p.to_numpy(),levels=[0],colors=BLACK,linewidths=.8)
    marked_line(b,2);b.set_xlabel(r'Additional member opinion, $x_\ell$');b.set_ylabel('Joint-support strength, γ');colorbar(fig,im,b,r'log($p_j/p_i$)')
    save(fig,'FigS4_event_diagnostics',3)

def S5(s):
    fig,axs=plt.subplots(1,3,figsize=(DOUBLE,2.75),layout='constrained')
    data=[s.field(cohort='primary30',profile='b_degree7',shape='bimodal',scheme=sc) for sc in ['M0','M2']]
    vmax=np.quantile(np.r_[data[0].ravel(),data[1].ravel()],.995)
    for i in range(3):
        ax=axs[i];panel(ax,'abc'[i],['B: M0','B: M2','B: M2 − M0'][i])
        im=density(ax,data[i],vmax=vmax) if i<2 else difference(ax,data[1]-data[0])
        ax.set_xlabel('Opinion, x');colorbar(fig,im,ax,'Density' if i<2 else 'Δ density')
        if i==0:ax.set_ylabel('t (expected participations per person)')
        else:ax.set_yticklabels([])
    save(fig,'FigS5_B_density',3)

def S6(s):
    fig,axs=plt.subplots(2,2,figsize=(DOUBLE,5.2),layout='constrained')
    for ax,profile,let,title0 in [(axs[0,0],'c_adaptive','a','C: frozen versus rewired'),(axs[0,1],'c_p20','b','C: directed dense')]:
        panel(ax,let,title0)
        for condition,ls in [('frozen','--'),('adaptive','-')]:
            for scheme0,col in [('M0',GRAY),('M2',C)]:
                z=s.get('archive_curve',profile=profile,shape='bimodal',scheme=scheme0,condition=condition,metric='multi_cluster',stratum='evaluation_truth').sort_values('time')
                if not len(z):continue
                ax.fill_between(z.time,z.ci_low,z.ci_high,color=col,alpha=.08,lw=0);ax.plot(z.time,z.value,color=col,ls=ls,lw=1.1,label=condition+', '+scheme0)
        ax.set_xlim(0,10);ax.set_ylim(0,1.03);ax.set_xlabel('t (expected participations per person)');ax.set_ylabel('Fraction with ≥2 clusters');ax.legend(frameon=False,fontsize=7.0)
    a=axs[1,0];panel(a,'c','Directed-dense support increments')
    i=0
    for profile in ['b_p20','c_p20']:
        z=s.get('archive_effect',profile=profile,shape='bimodal',scheme='gamma',metric='coexistence_time',gamma=2,h=.025)
        if not len(z):z=s.get('archive_effect',profile=profile,shape='bimodal',scheme='gamma',metric='coexistence_time',gamma=2)
        for r in z.itertuples():
            ci(a,r.value,i,r.ci_low,r.ci_high,marker='^' if profile.startswith('c') else 's');a.text(.98,i+.13,profile+', '+r.condition,transform=a.get_yaxis_transform(),ha='right',fontsize=7.0);i+=1
    zero(a);a.set_yticks([]);a.set_xlabel('Archived M2 − M0: ΔL');symmetric(a)
    a=axs[1,1];panel(a,'d','C: fixed-feedback re-scoring')
    z=s.get('archive_effect',profile='c_adaptive',shape='skewed',scheme='gamma',gamma=2,h=.025,metric='crowd_mse')
    labels=[]
    for y,r in enumerate(z.itertuples()):
        ci(a,-r.value*1e4,y,-r.ci_high*1e4,-r.ci_low*1e4,marker='^',size=3.6)
        labels.append(r.condition+' / '+('mode' if r.stratum=='initial_mode' else 'mean'))
    a.set_yticks(range(len(z)),labels,fontsize=7.0)
    zero(a);symmetric(a);a.set_xlabel(r'Wisdom gain: M2 − M0 (×$10^{-4}$)')
    save(fig,'FigS6_adaptive_dense_archive',4,{'cohort':'archival 12-network cross-check, not the primary cohort'})

def S7(s):
    fig,axs=plt.subplots(3,2,figsize=(DOUBLE,7.6),layout='constrained')
    for col,shape0 in enumerate(SHAPES):
        ax=axs[0,col];panel(ax,'ab'[col],('Right-skewed' if col==0 else 'Unequal bimodal')+': exact risk lines')
        for profile in PROFILES:
            z=s.get('risk',cohort='primary30',profile=profile,shape=shape0,scheme='M2-Mean',metric='delta_mse').sort_values('x');color,mk,label=FAMILY[profile]
            ax.fill_between(z.x,-z.ci_high*1e4,-z.ci_low*1e4,color=color,alpha=.15,lw=0);ax.plot(z.x,-z.value*1e4,color=color,lw=1.1,label=label)
            v=-z.value.to_numpy();xs=z.x.to_numpy();cross=np.flatnonzero(v[:-1]*v[1:]<=0)
            if len(cross):
                i=cross[0];root=xs[i]-v[i]*(xs[i+1]-xs[i])/(v[i+1]-v[i]);ax.scatter(root,0,marker='s',s=12,facecolors='white',edgecolors=color,lw=.8,zorder=4)
        ax.axvline(.5,color=GRAY,lw=.7,ls='--');ax.axvline(mode(shape0),color=BLACK,lw=.7);zero(ax,'y');ax.set_xlabel('Scoring truth, θ');ax.set_ylabel(r'Wisdom gain (×$10^{-4}$)');ax.legend(frameon=False,fontsize=6)
        ax=axs[1,col];panel(ax,'cd'[col],('Right-skewed' if col==0 else 'Unequal bimodal')+': gain by mechanism')
        rows=[];labels=[]
        for profile in PROFILES:
            for contrast in ['M0-Random','M2-M0','M2-Random','M2-Mean']:
                z=s.get('risk',cohort='primary30',profile=profile,shape=shape0,scheme=contrast).sort_values('x')
                rows.append(-z.value.to_numpy()*1e4);labels.append(FAMILY[profile][2]+' '+contrast)
        M=np.array(rows);limit=abs(M).max();xs=z.x.to_numpy();dx=xs[1]-xs[0]
        im=ax.pcolormesh(np.r_[xs-dx/2,xs[-1]+dx/2],np.arange(9),M,cmap=DIV,norm=TwoSlopeNorm(0,-limit,limit),rasterized=True)
        ax.set_yticks(np.arange(8)+.5,labels,fontsize=7.0);ax.set_xlabel('Scoring truth, θ');colorbar(fig,im,ax,r'Gain (×$10^{-4}$)')
        ax=axs[2,col];panel(ax,'ef'[col],('Right-skewed' if col==0 else 'Unequal bimodal')+': gain decomposition')
        labels=[];y=0
        for truth in ['mode','mean']:
            for profile in PROFILES:
                for metric,short,mk in [('delta_bias_square','Bias²','s'),('delta_variance','Variance','^'),('delta_mse','Total','o')]:
                    r=s.one('decomposition',cohort='primary30',profile=profile,shape=shape0,condition=truth,metric=metric)
                    ci(ax,-r.value*1e4,y,-r.ci_high*1e4,-r.ci_low*1e4,marker=mk,size=2.7)
                    labels.append(FAMILY[profile][2]+' '+truth+' '+short);y+=1
        ax.set_yticks(range(y),labels,fontsize=7.0);zero(ax);symmetric(ax,padding=1.02);ax.set_xlabel(r'Gain component (×$10^{-4}$)')
    save(fig,'FigS7_wisdom_components',6)

def effect_grid(s,ax,profile,field,metric,*,label):
    if field=='eta':
        z=s.get('grid_effect',cohort='phase30',profile=profile,shape='bimodal',metric=metric,h=.1,beta=5,mu=.25)
        ys=[0,.25,.5,.75,1]
    else:
        z=s.get('grid_effect',cohort='phase30',profile=profile,shape='asymmetric_bimodal',metric=metric,eta=.5,beta=5,mu=.25)
        ys=sorted(z.h.unique())
    xs=np.arange(0,4.01,.5);M=np.zeros((len(ys),len(xs)))
    for i,y in enumerate(ys):
        for j,x in enumerate(xs[1:],1):
            if field=='eta' and y==0:continue
            r=z[(z[field]==y)&(z.gamma==x)]
            if len(r)!=1:raise RuntimeError(f'Nonunique grid cell {field} {profile} {y} {x}: {len(r)}')
            M[i,j]=r.value.iloc[0]
    yy=np.asarray(ys);dy=np.diff(yy);ye=np.r_[yy[0]-dy[0]/2,(yy[:-1]+yy[1:])/2,yy[-1]+dy[-1]/2]
    allz=s.get('grid_effect',cohort='phase30',shape='bimodal' if field=='eta' else 'asymmetric_bimodal',metric=metric,beta=5,mu=.25,
               **({'h':.1} if field=='eta' else {'eta':.5}))
    limit=max(abs(allz.value).max(),1e-12)
    im=ax.pcolormesh(np.arange(-.25,4.26,.5),ye,M,cmap=DIV,norm=TwoSlopeNorm(0,-limit,limit),rasterized=True)
    ax.set_xlabel('Joint-support strength, γ');ax.set_ylabel('Participation share, η' if field=='eta' else 'Support radius, h');colorbar(ax.figure,im,ax,label)

def S8(s):
    fig,axs=plt.subplots(4,2,figsize=(DOUBLE,8.5),layout='constrained')
    for col,profile in enumerate(PROFILES):
        panel(axs[0,col],'ab'[col],FAMILY[profile][2]+': η × γ');effect_grid(s,axs[0,col],profile,'eta','coexistence_time',label='ΔL')
        panel(axs[2,col],'ef'[col],FAMILY[profile][2]+': normalized directed shift');effect_grid(s,axs[2,col],profile,'h','directional_shift_normalized',label='Normalized increment')
    for ax,param,let in [(axs[1,0],'beta','c'),(axs[1,1],'mu','d')]:
        panel(ax,let,'Local conformity' if param=='beta' else 'Update fraction')
        for profile in PROFILES:
            filt=dict(cohort='phase30',profile=profile,shape='bimodal',metric='coexistence_time',gamma=2,h=.1,eta=.5)
            filt['mu' if param=='beta' else 'beta']=.25 if param=='beta' else 5
            z=s.get('grid_effect',**filt).sort_values(param);col,mk,label=FAMILY[profile]
            ax.plot(z[param],z.value,color=col,lw=.9,label=label)
            for _,r in z.iterrows():ci(ax,r[param],r.value,r.ci_low,r.ci_high,orientation='v',marker=mk,size=3)
        ax.set_xlabel('β' if param=='beta' else 'μ');ax.set_ylabel('Support increment, ΔL');ax.legend(frameon=False);grid(ax)
    for col,profile in enumerate(PROFILES):
        ax=axs[3,col];panel(ax,'gh'[col],FAMILY[profile][2]+': support strength × radius')
        z=s.get('grid_effect',cohort='phase30',profile=profile,shape='bimodal',metric='coexistence_time',eta=.5,beta=5,mu=.25)
        ys=sorted(z.h.unique());xs=np.arange(0,4.01,.5);M=np.zeros((len(ys),len(xs)))
        for i,h0 in enumerate(ys):
            for j,ga in enumerate(xs[1:],1):M[i,j]=z[(z.h==h0)&(z.gamma==ga)].value.iloc[0]
        allz=s.get('grid_effect',cohort='phase30',shape='bimodal',metric='coexistence_time',eta=.5,beta=5,mu=.25)
        lim=abs(allz.value).max();yy=np.asarray(ys);ye=np.r_[yy[0]-(yy[1]-yy[0])/2,(yy[:-1]+yy[1:])/2,yy[-1]+(yy[-1]-yy[-2])/2]
        im=ax.pcolormesh(np.arange(-.25,4.26,.5),ye,M,cmap=DIV,norm=TwoSlopeNorm(0,-lim,lim),rasterized=True)
        ax.set_xlabel('Joint-support strength, γ');ax.set_ylabel('Support radius, h');colorbar(fig,im,ax,'ΔL')
        i=np.argmin(abs(yy-.1));ax.add_patch(plt.Rectangle((1.75,ye[i]),.5,ye[i+1]-ye[i],fill=False,ec=BLACK,lw=.8))
    save(fig,'FigS8_extended_parameter_maps',8)

def S9(s):
    fig,axs=plt.subplots(3,2,figsize=(DOUBLE,7.7),layout='constrained');a,b,c,d,e,f=axs.ravel()
    for ax,metric,let,title0 in [(a,'coexistence_time','a','Absolute support increment'),(b,'coexistence_time_relative_pct','b','Relative support increment')]:
        panel(ax,let,title0)
        for y,profile in enumerate(NETS):
            r=effect(s,profile,'M2-M0',metric=metric,cohort=cohort_for(profile));ci(ax,r.value,y,r.ci_low,r.ci_high,marker=FAMILY[profile][1])
        ax.set_yticks(range(7),[FAMILY[p][2] for p in NETS]);zero(ax);symmetric(ax);ax.set_xlabel('ΔL' if metric=='coexistence_time' else 'ΔL / L(M0) (%)')
    panel(c,'c','Coverage and support increment')
    for profile in NETS:
        ns=[300,1000,2000] if profile=='b_degree7' else [{'high_school':327,'hospital':75}.get(profile,300)]
        for n in ns:
            cohort='size30' if n in [1000,2000] else cohort_for(profile)
            u=s.units(cohort,profile=profile,n=n,shape='bimodal',scheme='M2');col,mk,label=FAMILY[profile]
            r=s.one('effect',cohort=cohort,profile=profile,n=n,shape='bimodal',scheme='M2-M0',metric='coexistence_time')
            cov=u.coverage.mean();fd=u.face_degree.mean();c.errorbar(cov,r.value,yerr=[[r.value-r.ci_low],[r.ci_high-r.value]],color=col,marker=mk,ms=3+np.log1p(fd),mfc=col if profile in PROFILES else 'white',elinewidth=.7,ls='')
            label0=label+str(n) if profile=='b_degree7' else label
            offset={'RING':(-5,8),'ER-CC300':(5,3),'ER-CC1000':(6,-9),'ER-CC2000':(5,8),'SW-CC':(-8,8),'SBM-CC':(5,4),'PA-CC':(5,-10),'HS':(-5,7),'HOSP':(-6,-12)}[label0]
            c.annotate(label0,(cov,r.value),xytext=offset,textcoords='offset points',fontsize=5.5,color=col,ha='right' if offset[0]<0 else 'left')
    c.set_xlim(-.03,1.10);c.set_ylim(-.05,1.25);c.set_xlabel('Fraction incident to ≥1 face');c.set_ylabel('Support increment, ΔL')
    panel(d,'d','Net effect at matched exposure')
    for y,profile in enumerate(NETS):
        r=effect(s,profile,'M2-P*',cohort=cohort_for(profile));ci(d,r.value,y,r.ci_low,r.ci_high,marker=FAMILY[profile][1])
    d.set_yticks(range(7),[FAMILY[p][2] for p in NETS]);zero(d);symmetric(d);d.set_xlabel('L(M2) − L(P*)')
    for ax,metric,letter,title in [(e,'edge_degree_tail','e','Ordinary degree distribution'),(f,'face_degree_tail','f','Face degree distribution')]:
        panel(ax,letter,title)
        for j,profile in enumerate(NETS):
            z=s.get('degree_distribution',cohort='structure30',profile=profile,metric=metric).sort_values('x')
            z=z[(z.x>=1)&(z.value>0)];color,mk,label=FAMILY[profile]
            ax.plot(z.x,z.value,color=color,lw=1,ls=['-','-','--','-.',':','--',':'][j],label=label)
        ax.set_xscale('log');ax.set_yscale('log');ax.set_xlabel('Node degree');ax.set_ylabel('Fraction with degree ≥ k')
        if ax is e:ax.legend(frameon=False,fontsize=5.8,ncol=3)
    save(fig,'FigS9_network_and_contact_details',6)

def S10(s):
    fig,axs=plt.subplots(3,2,figsize=(DOUBLE,7.3),layout='constrained')
    maps=s.get('information',cohort='information30',metric='support_delta_mse_true_relative_pct');limit=abs(maps.value).max()
    for col,profile in enumerate(PROFILES):
        ax=axs[0,col];panel(ax,'ab'[col],FAMILY[profile][2]+': extra wisdom gain from support')
        z=maps[maps.profile==profile];p=z.pivot(index='informed',columns='common_bias',values='value').sort_index().sort_index(axis=1)
        x=p.columns.to_numpy();y=p.index.to_numpy();M=-p.to_numpy()
        im=ax.pcolormesh(np.r_[x-.0125,x[-1]+.0125],np.r_[y-.05,y[-1]+.05],M,cmap=DIV,norm=TwoSlopeNorm(0,-limit,limit),rasterized=True)
        ax.contour(x,y,M,levels=[0],colors=BLACK,linewidths=.6);ax.set_xlabel('Common bias, b');ax.set_ylabel('Informed fraction');colorbar(fig,im,ax,'Extra gain (%)')
    a,b=axs[1];panel(a,'c','Initial modal accuracy');panel(b,'d','Direction relative to initial mode')
    e,f=axs[2];panel(e,'e','Whole-horizon reference origins');panel(f,'f','Path influence of informed members')
    for q,mk in [(.4,'o'),(.6,'s')]:
        u=s.units('noise30',gamma=2,informed=q)
        z=u.groupby('noise_ratio')[['mode_near_truth','directional_shift']].mean().reset_index()
        a.plot(z.noise_ratio,z.mode_near_truth,color=GRAY,marker=mk,mfc='white',ms=3,lw=.9,label=f'q = {q:g}')
        for profile in PROFILES:
            color,_,label=FAMILY[profile]
            v=u[u.profile==profile].groupby('noise_ratio').directional_shift.mean().reset_index()
            b.plot(v.noise_ratio,v.directional_shift,color=color,marker=mk,mfc='white',ms=2.5,lw=.9,label=f'{label}, q = {q:g}')
            z=s.get('noise',cohort='noise30',profile=profile,informed=q,gamma=2,metric='informed_influence').sort_values('noise_ratio')
            f.fill_between(z.noise_ratio,z.ci_low,z.ci_high,color=color,alpha=.12,lw=0)
            f.plot(z.noise_ratio,z.value,color=color,marker=mk,mfc='white',ms=2.6,lw=1,label=f'{label}, q = {q:g}')
    for profile in PROFILES:
        color,mk,label=FAMILY[profile]
        for gamma,ls in [(0,'--'),(2,'-')]:
            z=s.get('reference_diagnostic',cohort='noise30',profile=profile,informed=.6,gamma=gamma,condition='all',stratum='face',metric='uninformed_reference_fraction').sort_values('noise_ratio')
            e.fill_between(z.noise_ratio,z.ci_low*100,z.ci_high*100,color=color,alpha=.1,lw=0)
            e.plot(z.noise_ratio,z.value*100,color=color,ls=ls,marker=mk,mfc='white',ms=2.5,lw=1,label=f'{label}, M{gamma}')
        z=s.get('reference_diagnostic',cohort='noise30',profile=profile,informed=.6,gamma=2,condition='all',stratum='face',metric='uninformed_opportunity_fraction').sort_values('noise_ratio')
        e.plot(z.noise_ratio,z.value*100,color=color,ls=':',lw=.8)
    for ax in [a,b,e,f]:ax.set_xscale('log',base=2);ax.set_xticks([.25,1,4],['0.25','1','4']);ax.set_xlabel('Noise ratio')
    a.set_ylabel('Initial mode nearer the true component');a.set_ylim(-.05,1.05);a.legend(frameon=False,fontsize=6)
    b.set_ylabel('Directed displacement');zero(b,'y');b.legend(frameon=False,fontsize=5.8,ncol=2)
    e.set_ylabel('References from biased members (%)');e.legend(frameon=False,fontsize=5.8,ncol=2)
    for q in [.4,.6]:f.axhline(q,color=GRAY,ls='--',lw=.7)
    f.set_ylabel('Informed path weight');f.legend(frameon=False,fontsize=5.8,ncol=2)
    save(fig,'FigS10_information_and_noise',6,{'cohort':'noise30; whole-horizon diagnostic complements early window in main Fig6.'})

def S11(s):
    fig,axs=plt.subplots(2,2,figsize=(DOUBLE,5.3),layout='constrained')
    for ax,profile,let in [(axs[0,0],'d_ring','a'),(axs[0,1],'b_degree7','b')]:
        panel(ax,let,FAMILY[profile][2]+': leave-one-network-out')
        z=s.get('loo',profile=profile,metric='coexistence_time');z['index']=z.network_id.astype(int);z=z.sort_values('index')
        for r in z.itertuples():ci(ax,r.index,r.value,r.ci_low,r.ci_high,orientation='v',size=2.4)
        ax.set_xlabel('Omitted network');ax.set_ylabel('M2 − M0: ΔL');ax.set_xticks([0,10,20,29]);grid(ax)
    for ax,profile,let in [(axs[1,0],'d_ring','c'),(axs[1,1],'b_degree7','d')]:
        panel(ax,let,FAMILY[profile][2]+': cluster detector sensitivity')
        u=s.units('detector_sensitivity',profile=profile)
        for threshold,col,mk in [(1.,GRAY,'o'),(1.25,D,'s'),(1.5,AMBER,'^')]:
            xx=[];yy=[]
            for bw,g in u[u.beta==threshold].groupby('h'):
                p=g.pivot(index='network_id',columns='scheme',values='coexistence_time');m,l,h=boot_mean(p.M2-p.M0)
                xx.append(bw);yy.append(m);ci(ax,bw,m,l,h,orientation='v',marker=mk,size=3)
            ax.plot(xx,yy,color=col,lw=.9,label=f'Height multiplier {threshold:g}')
        ax.set_xlabel('KDE bandwidth');ax.set_ylabel('M2 − M0: ΔL');ax.set_xticks([.02,.025,.03]);ax.legend(frameon=False,fontsize=7.0);grid(ax)
    save(fig,'FigS11_robustness_checks',4)

def S12(s):
    fig,axs=plt.subplots(3,2,figsize=(DOUBLE,7.1),layout='constrained');a,b,c,d,e,f=axs.ravel()
    panel(a,'a','Observed joint bins')
    gain=s.get('emp_round',h=.1,metric='actual_gain');shift=s.get('emp_round',h=.1,metric='directional_shift')
    z=gain.merge(shift[['network_id','task_id','value']],on=['network_id','task_id'],suffixes=('_gain','_shift'))
    xe=np.unique(np.quantile(z.x,np.linspace(0,1,10)));ye=np.unique(np.quantile(z.value_shift,np.linspace(0,1,10)))
    count,_,_=np.histogram2d(z.x,z.value_shift,bins=[xe,ye]);total,_,_=np.histogram2d(z.x,z.value_shift,bins=[xe,ye],weights=z.value_gain)
    M=np.divide(total,count,out=np.full_like(total,np.nan),where=count>=4);lim=np.nanmax(abs(M))
    im=a.pcolormesh(xe,ye,M.T,cmap=DIV,norm=TwoSlopeNorm(0,-lim,lim),rasterized=True);colorbar(fig,im,a,'Observed wisdom gain')
    a.set_xlabel('A₀');a.set_ylabel('Directed displacement')
    for ax,metric,let,title0,sign,ylabel in [(b,'directional_shift','b','Modal-proxy bandwidth: displacement',1,'Directed displacement'),
            (c,'delta_true_mse','c','Modal-proxy bandwidth: accuracy',-1,'Observed wisdom gain')]:
        panel(ax,let,title0)
        for stratum,mk,col in [('mode_more_accurate','o',D),('mean_more_accurate','s',B)]:
            z=s.get('emp_stratum',stratum=stratum,metric=metric).sort_values('h')
            vals=sign*z.value.to_numpy();lo=np.minimum(sign*z.ci_low,sign*z.ci_high);hi=np.maximum(sign*z.ci_low,sign*z.ci_high)
            ax.plot(z.h,vals,color=col,lw=.9,label='Mode closer' if stratum.startswith('mode') else 'Mean closer')
            for x,y,l,h in zip(z.h,vals,lo,hi):ci(ax,x,y,l,h,orientation='v',marker=mk,size=3)
        ax.set_xticks([.05,.1,.15]);ax.set_xlabel('KDE bandwidth for initial mode');ax.set_ylabel(ylabel);zero(ax,'y');ax.legend(frameon=False,fontsize=7.0)
    panel(d,'d','Competing prediction mechanisms')
    labels=[]
    for y,(baseline,label) in enumerate([('mean','Mean'),('median','Median'),('two_step_mean','Two-step mean'),('distance_discount','Distance discount'),('center_weighted','Center weighted')]):
        r=s.one('emp_estimate',condition='all',metric='dense_minus_'+baseline)
        ci(d,-r.value*1e3,y,-r.ci_high*1e3,-r.ci_low*1e3);labels.append(label)
    d.set_yticks(range(5),labels);zero(d);symmetric(d);d.set_xlabel(r'Loss gain from dense reference (×$10^{-3}$)')
    panel(e,'e','Held-out predicted group gains')
    labels=[];y=0
    for stratum in ['mode_more_accurate','mean_more_accurate']:
        for model,label in [('mean','Mean'),('dense_reference','Dense')]:
            r=s.one('emp_prediction_check',stratum=stratum,scheme=model)
            ci(e,r.value*1e3,y,r.ci_low*1e3,r.ci_high*1e3);labels.append(('Mode closer' if stratum.startswith('mode') else 'Mean closer')+': '+label);y+=1
    e.set_yticks(range(4),labels,fontsize=7.0);zero(e);symmetric(e);e.set_xlabel(r'Predicted gain (×$10^{-3}$)')
    f.axis('off')
    save(fig,'FigS12_empirical_checks',5)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--only',type=int,nargs='*');args=parser.parse_args()
    setup();s=Store()
    for i,function in enumerate([S1,S2,S3,S4,S5,S6,S7,S8,S9,S10,S11,S12,S13],1):
        if args.only and i not in args.only:continue
        print('Drawing SI figure',i,flush=True);function(s)
