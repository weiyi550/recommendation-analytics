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
out=[];seg=[];pairs=[]
for dt in pd.date_range('2021-01-01','2022-07-01',freq='QS'):
    q=str(dt.date())
    def sql(s):return pd.read_sql_query(s,db,params={'q':q})
    h=sql("""WITH p AS (SELECT *,ROW_NUMBER() OVER(PARTITION BY customerID ORDER BY timestamp DESC,lastQuestionnaireDate DESC) rn
    FROM profile WHERE timestamp<:q AND lastQuestionnaireDate<:q),
    pos AS (SELECT customerID,ISIN,MAX(timestamp) lastday,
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
    # Pick illustrative cases after evaluation. No client IDs leave this script.
    import json
    if not out: examples=[]
    for name,mask in [('仅混合命中',mh&~bh),('仅热门命中',bh&~mh),('均未命中',~bh&~mh&new)]:
        if not mask.any():continue
        j=min(np.flatnonzero(mask),key=lambda i:x[i].sum())
        def ids(ix):return [str(v) for v in bal.columns[ix]]
        examples.append([q,name,ids(x[j]>0),ids(hot[j]),ids(cf[j]),ids(mix[j]),ids(actual[j])])
    (root/'cases.json').write_text(json.dumps(examples),encoding='utf8')
    pairs.append(pd.DataFrame({'id':bal.index,'diff':mh.astype(int)-bh.astype(int)}))
    repeat=(actual&(x>0)).any(1)
    buyers=bal.index.isin(y.customerID)
    p=h.drop_duplicates('customerID').set_index('customerID').loc[bal.index]
    p['profile_status']=np.where(p.riskLevel.isin(['Income','Balanced','Conservative','Aggressive']),p.riskLevel,'unverified')
    p['active180']=h.groupby('customerID').lastday.max().loc[bal.index]>=str((dt-pd.Timedelta(days=180)).date())
    p['holdings']=np.where(x.sum(1)>1,'multi','single')
    p['capacity']=p.investmentCapacity.fillna('unknown')
    p['new']=new;p['hot']=bh;p['cf']=ch;p['mix']=mh
    for label in ['profile_status','capacity','active180','holdings']:
        g=p.groupby(label).agg(users=('new','size'),new=('new','sum'),hot=('hot','sum'),cf=('cf','sum'),mix=('mix','sum')).rename_axis('level').reset_index()
        seg.append(g.assign(quarter=q,tag=label))
    out.append([q,len(x),buyers.sum(),repeat.sum(),new.sum(),(actual&allowed).any(1).sum(),bh.sum(),ch.sum(),mh.sum(),(mh&~bh).sum(),(bh&~mh).sum()])
r=pd.DataFrame(out,columns='start users buyers add new_all reachable popular itemCF hybrid hybrid_only popular_only'.split())
print(r.to_string(index=False));print(r.sum(numeric_only=True))
r.to_csv(root/'quarter.csv',index=False)
s=pd.concat(seg);s.to_csv(root/'segments.csv',index=False)
print(s[s.tag.isin(['active180','holdings'])].groupby(['tag','level'])[['users','new','hot','cf','mix']].sum())
z=pd.concat(pairs).groupby('id').agg(d=('diff','sum'),n=('diff','size'))
rng=np.random.default_rng(1214)
boot=[]
for k in range(50):
    ids=rng.integers(0,len(z),(100,len(z)))
    boot.extend(z.d.to_numpy()[ids].sum(1)/z.n.to_numpy()[ids].sum(1))
interval=np.quantile(boot,[.025,.975])*100
print('unique, CI pp',len(z),interval)
assert (r.hybrid-r.popular==r.hybrid_only-r.popular_only).all()
for tag,g in s.groupby('tag'):
    for name,total in [('users','users'),('new','new_all'),('hot','popular'),('mix','hybrid'),('cf','itemCF')]:
        assert (g.groupby('quarter')[name].sum().values==r[total].values).all()
pd.DataFrame([dict(unique_users=len(z),lower_pp=interval[0],upper_pp=interval[1])]).to_csv(root/'checks.csv',index=False)

