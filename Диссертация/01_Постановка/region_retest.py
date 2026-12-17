from region_dose import OUT,KEY,GEO,TASKS,Pool,curves,pd,np
from functools import partial

if __name__=='__main__':
    with Pool(4) as w:
        b=pd.DataFrame(sum(w.map(partial(curves,repeat=True),TASKS),[]),columns=KEY+['region','dose']+GEO+['base','gain'])
    a=pd.read_csv(OUT/'curves.csv')
    keys=KEY+['region']
    q=a.merge(b,on=keys+['dose'],suffixes=('','_new'),validate='1:1')
    assert len(q)==len(b) and all(np.allclose(q[c],q[c+'_new']) for c in GEO+['base'])
    q.to_csv(OUT/'retest.csv',index=False)
    for sz,f in q.groupby('size'):
        r=f.pivot(index=keys,columns='dose',values=['gain','gain_new','geometry'])
        r=r[r.gain[30].groupby(level=KEY).transform('size')>=2]
        print(sz,len(r))
        for x in [r.xs(30,level=1,axis=1),r.xs(60,level=1,axis=1)-r.xs(30,level=1,axis=1),r.xs(60,level=1,axis=1)]:
            z=x-x.groupby(level=KEY).transform('mean')
            print(z.corr().gain_new.round(3).to_dict(), 'by half', [round(a.gain.corr(a.gain_new),3) for _,a in z.groupby(level='half')])
