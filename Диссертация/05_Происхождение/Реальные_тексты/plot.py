"""Plot actual decision changes and the continuous shift by quartile."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

HERE = Path(__file__).resolve().parent
SOURCES = {"deepseek":("DeepSeek V4 Flash","#00746b","o"),
           "qwen":("Qwen3.5 4B","#b75618","s"),
           "fresh":("DeepSeek V4.1 Flash","#3d599b","D")}
INK = "#13344b"
plt.rcParams.update({"font.family":"DejaVu Sans","text.color":INK,"xtick.color":"#425e70",
                     "ytick.color":"#425e70","svg.hashsalt":"human-neutral"})

if __name__=="__main__":
    d = pd.read_csv(HERE/"human.csv").query('y==0')
    records = []
    for (gen,f),s in d.groupby(["generator","fold"]):
        s = s.sort_values("emb_"+gen)
        n = len(s)
        ids = np.array([0,n//4,n//2,n-n//4,n])
        for i in range(4):
            q = s.iloc[ids[i]:ids[i+1]]
            records.append(dict(generator=gen,fold=f,quarter=i+1,n=len(q),
                                **q[["dn","dp","dminus","dplus","Nminus","Pminus","Nplus","Pplus"]].mean().to_dict()))
    t = pd.DataFrame(records)
    t.to_csv(HERE/"quarters.csv",index=False,float_format="%.8f")
    averages = t.groupby(["generator","quarter"]).mean()
    fig,ax = plt.subplots(1,2,figsize=(9.3,3.15),sharey=True)
    fig.subplots_adjust(left=.056,bottom=.22,right=.986,top=.75,wspace=.14)
    for k,(metric,title) in enumerate([("dn","Вероятность ответа «минус»"),("dminus","Доля решений «минус»")]):
        a = ax[k]
        a.set_title(title,fontsize=11.4,fontweight="bold",loc="left",color=INK,pad=10)
        a.set_xticks(range(1,5),["1-я","2-я","3-я","4-я"])
        a.set_xlim(.83,4.17)
        a.set_ylim(-12,30)
        a.set_yticks([-10,0,10,20,30])
        a.tick_params(labelsize=9.5,length=0,pad=5)
        a.grid(axis="y",color="#dce4ec",lw=.9)
        a.spines[:].set_visible(False)
        a.axhline(0,color="#7e98a7",lw=1.2)
        for label,(nm,col,mark) in SOURCES.items():
            a.plot(range(1,5),averages.loc[label,metric],color=col,marker=mark,lw=2.2,markersize=7,
                   markeredgecolor="white",markeredgewidth=.8,label=nm)
    fig.text(.01,.951,"Изменение, п. п.",fontsize=11.4,fontweight="bold")
    fig.legend(*ax[0].get_legend_handles_labels(),loc="upper right",bbox_to_anchor=(.998,1.035),
               ncol=3,fontsize=9.8,frameon=False,handlelength=1.8,columnspacing=1.3,handletextpad=.45)
    fig.text(.51,.037,"Четверти реальных нейтральных сообщений от меньшего сходства с синтетикой к большему",
             ha="center",fontsize=9.9,color="#425e70")
    fig.savefig(HERE/"Сдвиг.svg",metadata={"Date":None},bbox_inches="tight",pad_inches=.035)
    print(averages[["dn","dminus","Pminus","Nminus"]].round(2).to_string())
