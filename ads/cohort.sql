WITH ranked AS (
 SELECT *,row_number() OVER w AS k,
 count(*) OVER (PARTITION BY uid,campaign) AS n,
 count(*) OVER (PARTITION BY uid,campaign,timestamp) AS ties
 FROM logs WINDOW w AS (PARTITION BY uid,campaign ORDER BY timestamp,rowid)
)
SELECT uid,campaign,max(n) AS exposures,max(ties) AS max_tie,
 max(case when k=1 then click end) c1,
 max(case when k=2 then click end) c2,
 max(case when k=3 then click end) c3,
 max(case when k=4 then click end) c4,
 max(case when k=5 then click end) c5
FROM ranked GROUP BY uid,campaign HAVING max(n)>=5
