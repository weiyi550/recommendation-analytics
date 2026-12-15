from pathlib import Path
import json,html,pandas as pd
r=Path(__file__).parent
q=pd.read_csv(r/'fund/quarter.csv')
s=pd.read_csv(r/'fund/segments.csv')
a=pd.read_csv(r/'ads/results.csv').iloc[0]
assert q.hybrid.sum()==278 and q.popular.sum()==250 and q.users.sum()==26592 and a.pairs==13664 and round(a.delta*100,2)==-14.34
f=(r/'fund/far.py').read_text('utf-8-sig')
def code(x):return '<pre>'+html.escape(x)+'</pre>'
data=[q.to_dict('records'),json.loads((r/'fund/cases.json').read_text()),s[s.tag.isin(['active180','holdings'])].to_dict('records'),[round(a['c'+str(i)]*100,2) for i in range(1,6)]]
page=(r/'layout.txt').read_text('utf-8-sig').replace('DATA_JSON',json.dumps(data)).replace('FUND_SQL',code(f[f.index('WITH p'):f.index('    y=sql')])).replace('RANK_CODE',code(f[f.index('    z=x'):f.index('    def hit')])).replace('ADS_SQL',code((r/'ads/cohort.sql').read_text('utf-8-sig')))
(r/'Demo.html').write_text(page,'utf8')
rows=pd.read_csv(r/'ads/results.csv')
assert list(rows['sample'])==['all','unique_time','ten_plus']
assert ((rows.gained-rows.lost)/rows.pairs-rows.delta).abs().max()<1e-10
ad=(r/'ads/page.txt').read_text('utf-8-sig').replace('DATA_HERE',rows.to_json(orient='records',double_precision=15)).replace('SQL_HERE',html.escape((r/'ads/cohort.sql').read_text('utf-8-sig')))
(r/'ads/Demo.html').write_text(ad,'utf8')
metrics=pd.read_csv(r/'fund/comparison.csv',dtype={'period':str})
intervals=pd.read_csv(r/'fund/intervals.csv',dtype={'period':str})
assert len(metrics)==350 and len(intervals)==21
payload='['+metrics.to_json(orient='records')+','+intervals.to_json(orient='records')+','+(r/'fund/contrast.json').read_text('utf8')+']'
(r/'Demo-v1.html').write_text(page,'utf8')
(r/'Demo.html').write_text((r/'comparison.txt').read_text('utf-8-sig').replace('PAYLOAD',payload),'utf8')
