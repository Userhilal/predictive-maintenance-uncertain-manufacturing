"""Aggregate internal results. No model loading."""
from .checkpoint import open_run, verified, check, HASH, L
from .sprint import record, datetime, timezone
import json
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import precision_recall_curve
from PIL import Image


def figures(stamp,ready,trained,analysis):
    root,_,info,x,m,saved = open_run(stamp,ready)
    a,b = root/'training',root/'analysis'
    check(verified(a,'trained.json',trained)['ready']==ready,'Training')
    check(verified(b,'analysis.json',analysis)['trained']==trained,'Analysis')
    out = root/datetime.now(timezone.utc).strftime('figures_%Y%m%dT%H%M%S%fZ')
    out.mkdir()
    report = json.loads((b/'comparison.json').read_bytes())
    sens = json.loads((b/'sensitivity.json').read_bytes())
    stats = report['metrics']
    names = ['Prior','HGB instantané','HGB temporel','LSTM','Sigmoïde S4 hors pli']
    keys = list(stats)
    colors = ['#526575','#b8521c','#006761','#5d48a5','#316eb4']
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})

    def save(fig,filename,title):
        fig.suptitle(title+' • développement interne',fontsize=14,fontweight='bold')
        fig.tight_layout()
        path = out/(filename+'.png')
        fig.savefig(path,dpi=300)
        plt.close(fig)
        with Image.open(path) as im:
            check(im.width>=2000,'Resolution')
            im.verify()

    y = m[737995:,3]
    w,dummy,hgb = saved.T
    fig,ax = plt.subplots(figsize=(9,5))
    for k,p,label,color in zip(keys,[dummy,hgb,np.load(a/'Boost.npy'),np.load(a/'LSTM.npy')],names,colors):
        precision,recall,_ = precision_recall_curve(y,p,sample_weight=w)
        if k=='Dummy':
            ax.axhline(stats[k]['weighted']['AP'],color=color,ls='--',label=label)
        else:
            ax.plot(recall,precision,color=color,label=label,lw=1.4)
    ax.set(xlabel='Rappel',ylabel='Précision',xlim=(0,1),ylim=(0,1.02))
    ax.legend()
    save(fig,'pr','Précision et rappel pondérés par véhicule')
    fig,axes = plt.subplots(1,3,figsize=(12,4))
    for i,(ax,metric) in enumerate(zip(axes,['AP','Brier','LogLoss'])):
        pos = np.arange(4)
        for j,(kind,label) in enumerate([('weighted','Véhicule'),('raw','Point')]):
            ax.barh(pos+(j-.5)*.38,[stats[k][kind][metric] for k in keys[:4]],.36,
                    label=label,color=['#006761','#90b2cf'][j])
        ax.set_yticks(pos,names[:4] if not i else ['']*4)
        ax.set_title(metric+(' ↑' if not i else ' ↓'))
    axes[-1].legend(loc='upper center',bbox_to_anchor=(.5,-.12),ncol=2)
    save(fig,'models','Comparaison à points identiques')
    fig,axes = plt.subplots(1,2,figsize=(10,5))
    for ax,limit in zip(axes,[1,.15]):
        ax.plot([0,limit],[0,limit],ls='--',color='0.65')
        for i,k in enumerate(keys[1:],1):
            cnt,score,rate = np.array(report['curves'][k]).T
            ax.scatter(score,rate,s=14+10*np.log10(cnt),color=colors[i],label=names[i])
        ax.set(xlabel='Score moyen',ylabel='Fréquence pondérée',xlim=(0,limit),ylim=(0,limit))
    axes[0].legend(fontsize=8)
    save(fig,'calibration','Fiabilité par tranche de 0,1 • taille selon log(effectif)')
    fig,axes = plt.subplots(1,2,figsize=(11,4))
    perm = np.array(list(sens['permutations'].values()))
    axes[0].barh(['S4 niveaux','S6 niveaux','S6 différences','S6 tendances','S6 contexte'],
                 perm.mean(1),color=colors[2])
    for i,values in enumerate(perm):
        axes[0].scatter(values,[i]*3,color='black',s=10)
    axes[0].set_xlabel('Perte d’AP pondérée • 3 permutations')
    axes[1].barh(['t','t − 1','t − 2','t − 3'],sens['occlusion'],color=colors[3])
    axes[1].set_xlabel('Variation absolue moyenne du score • 32 cas')
    axes[0].set_title('Groupes de prédicteurs HGB')
    axes[1].set_title('Occlusion par rang du relevé LSTM')
    save(fig,'importance','Sensibilité des explications')
    fig,ax = plt.subplots(figsize=(9,4.6))
    for i,k in enumerate(keys[1:4],1):
        ax.barh(np.arange(3)+(i-2)*.24,[case.get(k,{}).get('delta_AP',np.nan)
                for case in sens['robustness'].values()],.24,label=names[i],color=colors[i])
    ax.axvline(0,color='0.4',lw=1)
    ax.set_yticks(range(3),['Manquants +5 %','Bruit ±1 %','Retrait du précédent\n(modèles temporels)'])
    ax.set_xlabel('Variation d’AP pondérée • 256 véhicules')
    ax.legend(loc='lower center',bbox_to_anchor=(.5,1.01),ncol=3)
    save(fig,'robustness','Perturbations exploratoires')
    print(out)
    record(out,'figures.json',dict(analysis=analysis,code=HASH(L.Path(__file__))),
           sorted(f.name for f in out.iterdir()))


if __name__=='__main__':
    figures(*sys.argv[1:])
