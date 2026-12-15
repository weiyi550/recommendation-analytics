from pathlib import Path
import sqlite3, pandas as pd,numpy as np,hashlib
root=Path(__file__).resolve().parent
out=[]
for name in ['criteo_sample_01','criteo_fatigue_optimized']:
 p=root/(name+'.csv.gz')
 df=pd.read_csv(p,usecols=['uid','campaign','timestamp','click','conversion','conversion_id'])
 assert not df.isna().any().any() and df.click.isin([0,1]).all()
 assert ((df.conversion_id!=-1)==df.conversion).all()
 row=dict(file=name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),rows=len(df),users=df.uid.nunique(),campaigns=df.campaign.nunique(),CTR=df.click.mean(),labels=df.conversion.sum(),ids=df[df.conversion==1].conversion_id.nunique())
 out.append(row);print(row)
pd.DataFrame(out).to_csv(root/'audit.csv',index=False)
db=sqlite3.connect(':memory:')
df.to_sql('logs',db,index=False)
a=pd.read_sql((root/'cohort.sql').read_text('utf-8-sig'),db)
res=[]
for label,b in [('all',a),('unique_time',a[a.max_tie==1]),('ten_plus',a[(a.max_tie==1)&(a.exposures>=10)])]:
 rates=b[['c1','c2','c3','c4','c5']].mean()
 diff=b.c5-b.c1
 u=diff.groupby(b.uid).agg(['sum','size']).to_numpy()
 rng=np.random.default_rng(42)
 draws=np.vstack([u[rng.integers(len(u),size=(100,len(u)))].sum(1) for _ in range(50)])
 lo,hi=np.quantile(draws[:,0]/draws[:,1],[.025,.975])
 campaigns=diff.groupby(b.campaign).agg(['sum','size'])
 loo=(diff.sum()-campaigns['sum'])/(len(b)-campaigns['size'])
 if label=='unique_time':
  campaigns['omit_delta']=loo
  campaigns.to_csv(root/'campaigns.csv')
 r=dict(sample=label,pairs=len(b),users=len(u),campaigns=len(campaigns),**rates.to_dict(),delta=diff.mean(),lower=lo,upper=hi,omit_min=loo.min(),omit_max=loo.max(),lost=(diff==-1).sum(),gained=(diff==1).sum())
 print(r);res.append(r)
pd.DataFrame(res).to_csv(root/'results.csv',index=False)
