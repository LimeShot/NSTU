"""Plot the seven compositions of the linear-probe experiment."""
import os
os.environ.setdefault("MPLCONFIGDIR","/tmp/nstu-origin-mpl")
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
root=Path(__file__).resolve().parent
df=pd.read_csv(root/"mixtures.csv")
means=df.groupby('neg_fraction').mean()
x=means.index.to_numpy()*100
fig,axes=plt.subplots(1,2,figsize=(9.4,3.04),dpi=185)
fig.subplots_adjust(left=.075,bottom=.235,right=.967,top=.75,wspace=.31)
ink='#142c40'
colors=['#06766c','#b44619']
for ax in axes:
    ax.spines[:].set_visible(False)
    ax.set_xticks(x,[f"{i:.0f}" for i in x])
    ax.set_xlim(6,94)
    ax.grid(axis='y',color='#dfe6e9',lw=.8)
    ax.tick_params(length=0,pad=5,labelsize=9.7,colors=ink)
    ax.set_xlabel('Доля синтетики в отрицательном классе, %',fontsize=9.5,color=ink,labelpad=7)
    ax.set_axisbelow(True)
a,b=axes
a.set_ylim(-30,30)
a.set_yticks([-20,-10,0,10,20])
a.axhline(0,color='#9aacb7',lw=1)
a.set_title('Оценки нейтральных сообщений',fontsize=12,weight='bold',loc='left',pad=27,color=ink)
a.text(0,1.08,'P(минус) − P(плюс), п. п.',fontsize=10,color=ink,transform=a.transAxes)
for i,(k,name) in enumerate([('matched_real','Реальные'),('matched_synth','Синтетические')]):
    a.plot(x,means[k],lw=2.1,marker=('o','s')[i],ms=5,color=colors[i],zorder=4)
    a.text(92,(-13,24)[i],name,fontsize=9.4,color=colors[i],weight='bold',ha='right')
b.set_title('Тональность на реальных текстах',fontsize=12,weight='bold',loc='left',pad=27,color=ink)
b.text(0,1.08,'Макро-F1, %',fontsize=10,color=ink,transform=b.transAxes)
b.set_ylim(44,63.5)
b.set_yticks([45,50,55,60])
for _,g in df.groupby("fold"):
    b.plot(x,g.groupby('neg_fraction').real_macro.mean(),lw=1,color='#b5c8d3',zorder=2)
b.plot(x,means.real_macro,lw=2.2,marker='o',ms=5,color=ink,zorder=3)
for j,dy in [(0,-2.5),(3,2.25),(6,-2.65)]:
    b.text(x[j],means.real_macro.iloc[j]+dy,f"{means.real_macro.iloc[j]:.1f}".replace(".",","),ha='center',color=ink,fontsize=10,weight='bold')
fig.savefig(root.parent/"Доли.png",facecolor="white",dpi=215)
