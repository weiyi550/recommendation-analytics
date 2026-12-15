"""FAR-Trans fund analysis. Run from any directory. No synthetic observations."""
from pathlib import Path
import pandas as pd,numpy as np,sqlite3
root=Path(__file__).resolve().parent
a=pd.read_csv(root/'asset_information.csv')
c=pd.read_csv(root/'customer_information.csv')
if (root/'transactions.csv').exists():
    raw=pd.read_csv(root/'transactions.csv')
    assert len(raw)==388048
    raw[raw.ISIN.isin(a.loc[a.assetCategory=='MTF','ISIN'])].to_csv(root/'mtf.csv',index=False)
t=pd.read_csv(root/'mtf.csv')
assert len(t)==29666 and not t.duplicated(['customerID','ISIN','timestamp','transactionID']).any()
a=a[a.groupby('ISIN').assetCategory.transform('nunique')==1].query("assetCategory=='MTF'").sort_values('timestamp').drop_duplicates('ISIN')
t=t.merge(a[['ISIN','assetSubCategory']],on='ISIN',validate='m:1')
print(len(t),t.customerID.nunique(),t.ISIN.nunique())
db=sqlite3.connect(':memory:')
t.to_sql('tx',db,index=False)
c.to_sql('profile',db,index=False)
frames=[]; examples=[]; catalog={}
for dt in pd.date_range('2021-01-01','2022-07-01',freq='QS'):
    q=str(dt.date())
    def sql(s):return pd.read_sql_query(s,db,params={'q':q})
    h=sql("""WITH p AS (SELECT *,ROW_NUMBER() OVER(PARTITION BY customerID ORDER BY timestamp DESC,lastQuestionnaireDate DESC) rn
    FROM profile WHERE timestamp<:q AND lastQuestionnaireDate<:q),
    pos AS (SELECT customerID,ISIN,MAX(timestamp) lastday, MAX(CASE WHEN transactionType='Buy' THEN timestamp END) bought,
    SUM(CASE WHEN transactionType='Buy' THEN units ELSE -units END) units,
    MAX(CASE WHEN transactionType='Buy' AND transactionID>0 AND timestamp>=date(:q,'-180 days') THEN 1 ELSE 0 END) recent
    FROM tx WHERE timestamp<:q GROUP BY 1,2)
    SELECT pos.*,p.riskLevel,p.investmentCapacity FROM pos LEFT JOIN p ON pos.customerID=p.customerID AND p.rn=1""")
    y=sql("""SELECT DISTINCT customerID,ISIN FROM tx WHERE timestamp>=:q AND timestamp<date(:q,'+3 months')
    AND transactionType='Buy' AND transactionID>0""")
    bal=h.pivot(index='customerID',columns='ISIN',values='units').fillna(0)
    bal=bal.loc[(bal.max(axis=1)>1e-6)&(bal.min(axis=1)>=-1e-6)]
    x=(bal.to_numpy()>1e-6).astype(float)
    pop=h.groupby('ISIN').recent.sum().reindex(bal.columns).to_numpy()
    actual=pd.crosstab(y.customerID,y.ISIN).reindex(index=bal.index,columns=bal.columns,fill_value=0).to_numpy()>0
    z=x/np.maximum(1,np.sqrt(x.sum(axis=0)))
    sim=z.T@z
    np.fill_diagonal(sim,0)
    score=x@sim
    allowed=(pop>0)&(x==0)
    assert allowed.sum(axis=1).min()>=3
    def top(s):return np.argsort(-np.where(allowed,s,-np.inf),axis=1,kind='stable')[:,:3]
    hot=top(pop)
    cf=top(score+pop*1e-10)
    mix=np.array([list(dict.fromkeys([b[0],*f]))[:3] for b,f in zip(hot,cf)])
    def hit(ix):
        assert not np.take_along_axis(~allowed,ix,1).any()
        return np.take_along_axis(actual,ix,1).any(1)
    bh,ch,mh=map(hit,[hot,cf,mix])
    new=(actual&(x==0)).any(1)|bal.index.isin(y.loc[~y.ISIN.isin(bal.columns),'customerID'])
    # Fixed before comparison: 180-day half-life on the customer's held items.
    dates=h.pivot(index='customerID',columns='ISIN',values='bought').loc[bal.index,bal.columns]
    age=(dt-dates.apply(pd.to_datetime))/pd.Timedelta(days=1)
    assert np.isfinite(age.to_numpy()[x>0]).all()
    weighted=(x*np.exp2(-age.fillna(0).to_numpy()/180))@sim
    decay=top(weighted+pop*1e-10)
    def blend(n,other):
        return np.array([list(dict.fromkeys([*a[:n],*b]))[:3] for a,b in zip(hot,other)])
    ranks=dict(hot=hot,cf=cf,v1=mix,two=blend(2,cf),decay=decay,time_mix=blend(1,decay))
    active=(h.groupby('customerID').lastday.max().loc[bal.index]>=str((dt-pd.Timedelta(days=180)).date())).to_numpy()
    count=y[~y.ISIN.isin(bal.columns)].groupby('customerID').size().reindex(bal.index,fill_value=0).to_numpy()+(actual&(x==0)).sum(1)
    assert (new==(count>0)).all()
    catalog[q]=set(bal.columns[allowed.any(0)])
    d=pd.DataFrame(dict(uid=bal.index,q=q,active=active,multi=x.sum(1)>1,count=count))
    discount=1/np.log2(np.arange(2,5))
    for name,ix in ranks.items():
        assert (np.diff(np.sort(ix),axis=1)>0).all()
        rel=np.take_along_axis(actual,ix,1)
        d[name]=hit(ix).astype(int)
        d[name+'_k']=rel.sum(1)
        d[name+'_n']=(rel@discount)/np.r_[1,discount.cumsum()][count.clip(max=3)]
        d[name+'_items']=list(map(tuple,bal.columns.to_numpy()[ix]))
    frames.append(d)
    for tag in ['two','time_mix']:
        for val in [1,-1]:
            idx=np.flatnonzero(d[tag]-d.v1==val)
            if len(idx):
                j=idx[0]
                examples.append([q,tag,int(val),list(bal.columns[x[j]>0]),list(d.v1_items[j]),list(d[tag+'_items'][j]),list(y.loc[y.customerID==bal.index[j],'ISIN'])])
import json
df=pd.concat(frames,ignore_index=True)
old=pd.read_csv(root/'quarter.csv')
for a,b in zip(['hot','cf','v1','count'],['popular','itemCF','hybrid','new_all']):
    assert np.array_equal(df[a].gt(0).groupby(df.q).sum(),old[b])
# Lock a separate model per activity group using only 2021 hits. Prefer V1 on ties.
opts=['v1','hot','cf','two','decay','time_mix']
choice=df[df.q<'2022'].groupby('active')[opts].sum().idxmax(axis=1).to_dict()
print(choice)
for suffix in ['','_k','_n','_items']:
    df['segment'+suffix]=df[choice[True]+suffix].where(df.active,df[choice[False]+suffix])
opts+=['segment']
periods={'all':df,'2021':df[df.q<'2022'],'2022':df[df.q>='2022'],**dict(tuple(df.groupby('q')))}
rows=[]
for period,v in periods.items():
    for group,m in [('all',v),('active',v[v.active]),('quiet',v[~v.active]),('single',v[~v.multi]),('multi',v[v.multi])]:
        for name in opts:
            bought=m['count']>0
            k=m[name+'_k']
            rows.append([period,group,name,len(m),int(bought.sum()),m[name].sum(),100*m[name].mean(),100*k.mean()/3,100*(k/m['count'].replace(0,np.nan)).mean(),100*m.loc[bought,name+'_n'].mean(),100*len(set().union(*m[name+'_items']))/len(set().union(*(catalog[i] for i in m.q.unique()))),int((m[name]>m.v1).sum()),int((m[name]<m.v1).sum())])
r=pd.DataFrame(rows,columns='period group model n buyers hits hr precision recall ndcg coverage wins losses'.split())
r.to_csv(root/'comparison.csv',index=False,float_format='%.7f')
print(r.iloc[:105].query("group=='all'").round(3).to_string(index=False))
(root/'contrast.json').write_text(json.dumps(examples),encoding='utf8')
# Paired resampling: keep each customer's full history together.
intervals=[]
for period in ['2022','all','2021']:
    m=periods[period]
    g=m.groupby('uid')
    sizes=g.size().to_numpy()
    diffs=g[opts].sum().to_numpy(dtype=float)
    diffs-=diffs[:,[0]]
    rng=np.random.default_rng(1214)
    samples=[]
    for _ in range(50):
        ids=rng.integers(0,len(sizes),(100,len(sizes)))
        weights=np.array([np.bincount(v,minlength=len(sizes)) for v in ids],dtype=float)
        samples.append(100*(weights@diffs)/(weights@sizes)[:,None])
    for name,(lo,hi) in zip(opts,np.quantile(np.vstack(samples),[.025,.975],axis=0).T):
        intervals.append([period,name,lo,hi])
ci=pd.DataFrame(intervals,columns=['period','model','lo','hi'])
ci.to_csv(root/'intervals.csv',index=False)
print(ci.head(14))
print(df.groupby('multi').apply(lambda v:sum(v.v1_items!=v.time_mix_items),include_groups=False))
print(r[r.recall.isna()].shape)
print(examples[:2])
