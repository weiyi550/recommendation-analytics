# 推荐策略分析 · 基金交叉销售与曝光频次

**魏毅 · Yi Wei**　|　Python · SQLite · pandas · NumPy

[基金回测与标签口径](fund/)　·　[曝光分析与 SQL](ads/)　·　[下载基金演示](https://github.com/weiyi550/recommendation-analytics/raw/refs/heads/main/Demo.html)

[下载独立广告演示](https://github.com/weiyi550/recommendation-analytics/raw/refs/heads/main/ads/Demo.html)　·　[实验设计与指标口径](experiment.md)

下载 Demo.html 后用浏览器打开。页面内可切换真实历史案例，查看三种策略的候选名单、实际买入和计算代码。GitHub 文件预览只展示源码。

## 01　基金交叉销售

理财页有三个推荐位。每季初从客户尚未持有、近 180 天有买入记录的基金中选择三只，当季买入任一只即计为一次命中。未买入者保留在分母内。

| 2021 Q1 至 2022 Q3 | 命中客户季度 | 命中率 |
|---|---:|---:|
| 近 180 天买家数排序 | 250 | 0.94% |
| 基金共持余弦相似度 | 254 | 0.96% |
| 热门首位与两个个性化候选 | 278 | 1.05% |

5,972 名客户贡献 26,592 个客户季度。混合策略比热门榜多命中 28 个，其中 22 个来自近 180 天没有交易的组。2022 Q2 混合策略反而少命中 5 个。建议保留热门对照，按活跃度分层检验新购增量。离线记录无法证明展示后的因果效果。

[逐季结果](fund/quarter.csv) · [分层结果](fund/segments.csv) · [实现](fund/far.py)

## 02　曝光频次与点击

在 50 万行独立广告样本中，13,664 个用户与活动组合至少出现五次。首次观测点击率为 52.85%，第五次为 38.50%，配对净差为 −14.34 个百分点。重复曝光组存在选择偏差，无法据此直接设定频次上限。

[窗口函数](ads/cohort.sql) · [分组与敏感性分析](ads/results.csv) · [实现](ads/run.py)

## 复现

使用 Python 3.12，在本目录运行以下命令。只重建展示页时，无需原始数据，安装依赖后直接执行最后一行。

~~~bash
python -m pip install -r requirements.txt
python fund/far.py
python ads/run.py
python build.py
~~~

完整重算前请按两个项目的 README 准备数据。公开仓库不包含客户明细与广告原始日志。案例按结果挑选用于解释算法，不用于估计总体效果。两个数据集互相独立，代码及文档使用 AI 辅助制作。

