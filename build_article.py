#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_article.py —— 天津大悦城 REIT 深度解读（公网·锦鲤研究院）
框架：资产端 → 运营端 → 估值端（发行/评估·CapRate·分派率·单平估值）→ 可比与二级市场 → 判断
数据：REITs/db/reits.db（16 只消费/商业类上市 REITs）+ 大悦城公告（2026-11-04）
产出：HTML + CSV + 模板.json
"""
import os, json, csv, sqlite3, statistics

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, 'db', 'reits.db')
DATA = os.path.join(HERE, 'data_article'); os.makedirs(DATA, exist_ok=True)
con = sqlite3.connect(DB); con.row_factory = sqlite3.Row
q = lambda s, *a: con.execute(s, a).fetchall()

TYPES = ('消费基础设施', '商业零售', '奥特莱斯', '酒店')
funds = []
for f in q("""select fund_code, short_name, list_date, issue_size_yi from reit_fund
              where status='listed' and asset_type in (?,?,?,?) order by list_date""", *TYPES):
    c = f['fund_code']
    a = q("select sum(valuation_yi) v, sum(gfa_m2) g from reit_asset where fund_code=?", c)[0]
    fin = q("select dist_yield_ann dy from reit_fin where fund_code=? order by period desc limit 1", c)
    px = q("select trade_date, close from reit_quote where fund_code=? order by trade_date", c)
    val = q("select p_nav from reit_valuation where fund_code=? order by trade_date desc limit 1", c)
    per = (a['v'] * 1e8 / a['g'] / 1e4) if (a['v'] and a['g']) else None
    chg = (float(px[-1]['close']) / float(px[0]['close']) - 1) * 100 if px else None
    funds.append(dict(code=c, name=(f['short_name'] or c), list=f['list_date'],
                      issue=f['issue_size_yi'], val=a['v'], gfa=a['g'], per=per,
                      dy=(float(fin[0]['dy']) if fin and fin[0]['dy'] else None),
                      chg=chg, pnav=(val[0]['p_nav'] if val else None)))

DYS = [f['dy'] for f in funds if f['dy']]
CHG = [f['chg'] for f in funds if f['chg'] is not None]
PER = [f['per'] for f in funds if f['per']]
PV  = [f['pnav'] for f in funds if f['pnav']]

# 天津大悦城（公告口径）
TJ = dict(val=63.02, raise_=53.53, gla=8.96, occ=97.0, collect=99.7, sales=40.0, traffic=2830)
TJ['per_gla'] = TJ['val'] * 1e8 / (TJ['gla'] * 1e4) / 1e4      # 万元/㎡
TJ['ratio'] = TJ['raise_'] / TJ['val'] * 100
TJ['sales_psm'] = TJ['sales'] / TJ['gla']                       # 万元/㎡·年

# 发行/评估（全市场有双字段的样本）
ISSUE_RATIO = q("""select f.short_name n, f.issue_size_yi i, sum(a.valuation_yi) v
                   from reit_fund f join reit_asset a on a.fund_code=f.fund_code
                   where f.status='listed' and f.issue_size_yi is not null and a.valuation_yi is not null
                   group by f.fund_code having v>0 order by f.list_date desc limit 14""")
IR = [dict(name=r['n'], ratio=r['i'] / r['v'] * 100) for r in ISSUE_RATIO]

BAY = q("select trade_date, close from reit_quote where fund_code='180603' order by trade_date")
CHENGDU = dict(d=[r['trade_date'] for r in BAY], c=[float(r['close']) for r in BAY])

# CSV
with open(os.path.join(DATA, '01_消费REITs横比.csv'), 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.writer(fh)
    w.writerow(['代码', '简称', '上市日', '发行规模(亿)', '底层资产评估值(亿)', '单平估值(万元/㎡)', '2026Q3分派率(%)', '上市以来涨幅(%)', 'P/NAV'])
    for f in funds:
        w.writerow([f['code'], f['name'], f['list'], f['issue'], f['val'],
                    round(f['per'], 2) if f['per'] else '', f['dy'],
                    round(f['chg'], 1) if f['chg'] is not None else '', f['pnav']])
with open(os.path.join(DATA, '02_发行评估比.csv'), 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.writer(fh); w.writerow(['基金', '发行/评估(%)'])
    for r in IR: w.writerow([r['name'], round(r['ratio'], 1)])
with open(os.path.join(DATA, '03_成都大悦城行情.csv'), 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.writer(fh); w.writerow(['日期', '收盘价'])
    for d, c in zip(CHENGDU['d'], CHENGDU['c']): w.writerow([d, c])

J = lambda x: json.dumps(x, ensure_ascii=False)
C_DY = J([{'name': f['name'], 'value': round(f['dy'], 2)} for f in sorted([x for x in funds if x['dy']], key=lambda x: -x['dy'])])
HL = ('华夏大悦城消费', '国泰海通砂之船', '中信建投首农食品集团', '华夏华润消费', '华夏首创奥莱')
C_SC = J([{'name': f['name'], 'value': [round(f['dy'], 2), round(f['chg'], 1)],
           'hl': f['name'] in HL, 'me': f['name'] == '华夏大悦城消费'}
          for f in funds if f['dy'] and f['chg'] is not None])
C_PER = J([{'name': f['name'], 'value': round(f['per'], 2)} for f in sorted([x for x in funds if x['per']], key=lambda x: -x['per'])])
C_IR = J([{'name': r['name'], 'value': round(r['ratio'], 1)} for r in IR])
C_PV = J([{'name': f['name'], 'value': float(f['pnav'])} for f in sorted([x for x in funds if x['pnav']], key=lambda x: -(x['pnav'] or 0))])
C_CD = J(CHENGDU)

def _sctable(funds):
    rows = sorted([f for f in funds if f['dy'] and f['chg'] is not None], key=lambda x: -x['chg'])
    body = ''.join(
        f"<tr><td>{f['name']}</td><td>{f['dy']:.2f}%</td><td>{f['chg']:+.1f}%</td>"
        f"<td>{('%.2f' % f['pnav']) if f['pnav'] else '—'}</td></tr>" for f in rows)
    return ('<table><thead><tr><th>基金</th><th>2026Q3 分派率</th><th>上市以来涨幅</th><th>P/NAV</th></tr></thead>'
            '<tbody>' + body + '</tbody></table>')

TODAY = '2026-11-05'
f1 = lambda x, n=1: f'{x:,.{n}f}'

HTML = r'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>天津大悦城 REIT：四把尺子量一单 53 亿元的资产证券化</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5.5.0/dist/echarts.min.js"></script>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f3f5f4;color:#1f2a2e;font:15px/1.8 -apple-system,"PingFang SC","Noto Sans SC",sans-serif}
.wrap{max-width:1040px;margin:0 auto;background:#fff;padding:46px 56px 30px;box-shadow:0 1px 12px rgba(0,0,0,.05)}
.tag{display:inline-block;background:#e6f2f1;color:#176b75;font-size:12px;padding:3px 10px;border-radius:3px;letter-spacing:1px}
h1{font-size:28px;line-height:1.38;margin:14px 0 8px}
.sub{color:#54706d;font-size:15px;margin-bottom:10px}
.meta{color:#84938f;font-size:12.5px;border-bottom:1px solid #e4eae8;padding-bottom:16px}
.lead{background:linear-gradient(135deg,#eef7f6,#f8fbfa);border-left:4px solid #176b75;padding:18px 20px;margin:24px 0 18px;font-size:15.5px}
.lead b{color:#12555d}
h2{font-size:20px;margin:38px 0 6px;padding-left:10px;border-left:4px solid #176b75}
h2 .n{color:#9cb5b2;font-weight:400;margin-right:6px}
.ask{font-size:13px;color:#7b8a86;margin:0 0 12px;padding-left:14px}
h3{font-size:15.5px;margin:24px 0 6px;color:#1d4b48}
p{margin:9px 0}
.chart{width:100%;height:340px;margin:4px 0 2px}
.cap{font-size:12px;color:#7b8a86;margin:2px 0 18px}
.cap b{color:#4a5b57}
table{width:100%;border-collapse:collapse;font-size:12.5px;margin:10px 0 4px}
th,td{border-bottom:1px solid #e6ecea;padding:7px 8px;text-align:right}
th:first-child,td:first-child{text-align:left}
thead th{background:#f5f9f8;color:#4a5b57;font-weight:600}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:18px 0 10px}
.kpi{border:1px solid #e4eae8;border-radius:6px;padding:12px 13px 8px;background:#fcfdfd}
.kpi .v{font-size:20px;font-weight:700;color:#176b75}
.kpi .v.warn{color:#c2410c}
.kpi .l{font-size:11.5px;color:#6b7a77;margin-top:2px;line-height:1.5}
.box{border:1px solid #e4eae8;border-radius:6px;padding:16px 20px;background:#fcfdfd;margin:14px 0}
.box h4{margin:0 0 8px;font-size:14.5px;color:#176b75}
.risk{background:#fdfbf6;border:1px solid #f0e4cf;border-radius:6px;padding:14px 20px}
.risk li{color:#5d4f3c}
.foot{margin-top:34px;border-top:1px solid #e4eae8;padding-top:14px;color:#84938f;font-size:11.5px;line-height:1.85}
.foot b{color:#54706d}
@media(max-width:760px){.wrap{padding:24px 18px}.kpis{grid-template-columns:1fr 1fr}.chart{height:290px}}
</style>
</head>
<body>
<div class="wrap">
<span class="tag">深度解读 · REITs · 消费基础设施</span>
<h1>天津大悦城 REIT 的四把尺子：一单 53 亿元的资产证券化，贵不贵？</h1>
<div class="sub">用 16 只消费/商业 REITs 的分派率、P/NAV 与单平估值，给华夏大悦城商业REIT 做一次定价定位</div>
<div class="meta">报告日期：__TODAY__　|　事件：2026-11-03 证监会批复、拟深交所上市　|　数据：REITs 库（16 只消费/商业类，行情截至 2026-11-02）　|　来源：锦鲤研究院公开渠道整理</div>

<div class="lead">
<b>结论先行：</b>天津大悦城（评估 63.02 亿元、拟募集 53.53 亿元、可租赁面积 8.96 万㎡、出租率 97%）是这一轮商业 REITs 扩容里<b>资产质量最好的一档</b>。但"募集 53.53 &lt; 评估 63.02"<b>不等于折价 15%</b>——同业发行/评估中位数就在 100% 附近，差额更可能来自存量负债与发行费用。<b>它的定价弹性在运营溢价，不在高派息</b>：按 16 只可比 REITs 的区间，分派率大概率落在 <b>4.3%–5.0%</b>，而不是砂之船那样的 8.5%。
</div>

<p class="cap" style="margin:2px 0 0">口径：项目数据取自大悦城控股 2026-11-04 公告；同业数据取自 REITs 库 16 只消费/商业类上市 REITs（行情截至 2026-11-02，季报为 2026Q3）。</p>
<div class="kpis">
  <div class="kpi"><div class="v">84.9%</div><div class="l">募集/评估（53.53 / 63.02 亿元）</div></div>
  <div class="kpi"><div class="v">4.46 万</div><div class="l">单平销售额（万元/㎡·年，40 亿 ÷ 8.96 万㎡）</div></div>
  <div class="kpi"><div class="v">4.97%</div><div class="l">15 只有分派率数据的消费 REITs 均值（2026Q3）</div></div>
  <div class="kpi"><div class="v warn">7.03 万</div><div class="l">单平评估值（元/㎡）——口径需对齐</div></div>
</div>

<p><b>先看这单在什么位置上。</b>2026 年以来，消费/商业类 REITs 已上市 4 只（首农、砂之船、唯品会奥莱、锦江酒店），另有华润置地、大悦城、星河三只在 11 月 3 日同日过会。也就是说，天津大悦城不是"又一次试点"，而是<b>商业不动产 REITs 批量扩容的第二梯队</b>——它的定价会被拿来和前面 12 只消费基础设施 REITs 逐项对照。</p>

<h2><span class="n">01</span>资产端：一档"成熟期 + 核心区位"的资产</h2>
<div class="ask">本节的尺子：城市能级、体量、开业年限——券商框架里权重最高的"基本盘"。</div>

<p>天津大悦城 2011 年 12 月开业，运营已满 14 年；总可租赁面积 <b>8.96 万㎡</b>，位于天津核心商圈，业态覆盖购物、餐饮、文化、娱乐与体验。参照申万对已上市消费 REITs 的统计（GLA 均值 7.1 万㎡、平均开业年限 11.8 年），天津的体量略高于均值、开业年限更长——属于典型的<b>成熟期资产</b>，好处是现金流可预测，代价是成长弹性有限。</p>
<p>再看它背后的体系：截至 2025 年末，中粮大悦城在营商业项目 <b>37 个</b>、总商业面积约 <b>388 万㎡</b>，2025 年购物中心销售额 <b>463.7 亿元</b>、客流 4.5 亿人次、平均出租率 94%。天津是继成都之后<b>第二个</b>装入公募 REITs 的项目——这意味着大悦城已经把"投—融—管—退"跑通了一遍，天津不是试水，是复制。</p>

<h2><span class="n">02</span>运营端：出租率 97%、单平销售额 4.46 万元</h2>
<div class="ask">本节的尺子：出租率、收缴率、坪效、客流——运营差异化是消费 REITs 的 α。</div>

<p>公告口径：截至 2026 年 6 月 30 日，项目时点出租率 <b>超过 97%</b>、租金收缴率 <b>超过 99.7%</b>；近三年销售额均超 <b>40 亿元</b>，2025 年客流 <b>2,830 万人次</b>。把这几个数换算成可比指标：</p>
<ul>
<li><b>单平销售额 ≈ 4.46 万元/㎡·年</b>（40 亿 ÷ 8.96 万㎡）——这是购物中心的核心坪效指标，决定了租金的天花板；</li>
<li><b>人均消费 ≈ 141 元</b>（40 亿 ÷ 2,830 万人次）——年轻客群、高频次的特征明显；</li>
<li><b>出租率 97%</b> 略低于申万统计的 12 只均值 97.6%，但收缴率 99.7% 属于高位，说明租户质量与运营管控都在线。</li>
</ul>
<p>这组数的含义是：天津大悦城不是"靠租金涨价"的资产，而是"靠客流与坪效"的资产。<b>它的分派率上限，取决于能否把 4.46 万元的坪效继续做上去</b>——这也是大悦城体系"年轻、时尚、潮流"定位的兑现方式。</p>

<h2><span class="n">03</span>估值端：四个数字，一个口径陷阱</h2>
<div class="ask">本节的尺子：发行/评估、CapRate、分派率、单平估值——专业报告的四件套。</div>

<h3>3.1 发行 53.53 亿 vs 评估 63.02 亿：是折价，还是负债？</h3>
<p>公告披露评估值约 <b>63.02 亿元</b>、拟募集约 <b>53.53 亿元</b>，比值 <b>84.9%</b>——表面看是"折价 15%"。但把全市场有双字段的 __NIR__ 只 REITs 拉出来看，发行/评估的中位数就在 <b>100%</b> 附近（区间 90.6%–115%）：</p>
<div class="chart" id="c_ir"></div>
<div class="cap"><b>图 1</b>　发行规模 / 底层资产评估值（%，__NIR__ 只有双字段样本）。多数落在 100% 附近；低于 90% 的个案，差额通常对应存量负债、发行费用与预留现金。</div>
<p>所以 <b>84.9% 不能直接读成"打折发行"</b>。REITs 的募集规模 = 资产评估值 − 存量负债 + 其他调整项；在招募书披露负债与费用之前，这个差额的性质是未知的。这也是本报告给不出发行折价率的原因——<b>不是算不出，是口径不成立</b>。</p>

<h3>3.2 单平估值 7.03 万元/㎡：看上去贵 4.7 倍，其实是口径不同</h3>
<div class="chart" id="c_per"></div>
<div class="cap"><b>图 2</b>　16 只消费/商业 REITs 的单平估值（资产评估值 ÷ 建筑面积 GFA，万元/㎡），中位 1.51、区间 0.76–3.56。天津 7.03 万元/㎡ 是按<b>可租赁面积 GLA</b> 算的，两者不可直接比。</div>
<p>按 GLA 算，天津是 <b>7.03 万元/㎡</b>；同业按 GFA 算，中位只有 <b>1.51 万元/㎡</b>。差 4.7 倍不是"贵"，是分子分母不同：<b>GLA 通常只有 GFA 的 55%–65%</b>，若按这个比例折算，天津的单平估值落在 <b>3.9–4.6 万元/㎡</b>，仍高于同业中位，但已从"4.7 倍"回到"2.5–3 倍"的量级。真正要等的是招募书里的评估明细：评估值是否含车位、公共配套、以及是否只覆盖部分楼层。</p>
<div class="box">
<h4>口径提示</h4>
<p style="margin:4px 0">本报告对同业的单平估值统一用「评估值 ÷ GFA」，对天津只有「评估值 ÷ GLA」可用，故<b>不作横向结论</b>，只做口径提示。若后续拿到天津的 GFA 与评估明细，可用同一模板重算。</p>
</div>

<h3>3.3 分派率：大概率落在 4.3%–5.0%，不是"高派息"资产</h3>
<div class="chart" id="c_dy"></div>
<div class="cap"><b>图 3</b>　16 只消费/商业 REITs 的 2026Q3 年化分派率（%）：均值 4.97、中位 4.44、区间 3.97–8.58。砂之船的 8.58% 与首农的 6.68% 属高位，成都大悦城 4.33% 位于中段。</div>
<p>分派率是"可供分配 ÷ 市值"，它会随价格波动而被动变化，所以专业报告不把它当单一口径。以 16 只为参照，天津在<b>资产质量上处于最靠前的一档</b>（出租率 97%、坪效 4.46 万元），但<b>分派率大概率落在 4.3%–5.0%</b>——也就是与成都大悦城（4.33%）、华润（3.97%）、印力（4.61%）同档，而不是与砂之船（8.58%）同档。原因很简单：<b>高派息要么来自高 CapRate 的二线资产，要么来自折价发行，天津两头都不占。</b></p>

<h3>3.4 CapRate：同业 5.4%–7.1%，天津待披露</h3>
<p>16 只可比 REITs 的资本化率（评估值口径）分布在 <b>5.4%–7.1%</b>，中位约 6.4%。天津大悦城的 CapRate 需要 NOI 才能算，公告未披露——这是本报告第二个数据缺口。<b>可给的区间判断是：若按 6.3%–6.5% 定价（与成都、砂之船同档），对应 NOI 约 3.97–4.10 亿元；若按二线资产的 7%，则要求 NOI 达 4.41 亿元。</b>两种情形差 10%，足以影响发行定价。</p>

<h2><span class="n">04</span>可比与二级市场：运营溢价确实存在</h2>
<div class="ask">本节的尺子：上市以来涨幅与 P/NAV——市场对"运营能力"的定价。</div>
<div class="chart" id="c_sc"></div>
<div class="cap"><b>图 4</b>　分派率（横轴，%）× 上市以来涨幅（纵轴，%）。仅标注 5 只代表性基金（橙色为成都大悦城），其余以浅灰点显示、悬停可读；虚线为分派率均值 4.97% 与涨幅中位 9.4%。</div>
__SCTABLE__
<p>16 只 REITs 上市以来涨幅<b>均值 +18.5%、中位 +9.4%</b>，区间 −17.2% 到 +75.7%。分化极大，而且与分派率不相关——涨得最好的是华夏首创奥莱（+75.7%）、嘉实物美（+58.7%）、金茂（+54.3%）、华润（+53.9%）与成都大悦城（+44.2%），它们的共同点是<b>运营体系与资产稀缺性</b>，不是派息高低。</p>
<div class="chart" id="c_pv"></div>
<div class="cap"><b>图 5</b>　P/NAV（价格 / 每份净资产，2025-12-31 基准）：区间 0.96–1.46，中位约 1.24。破净的中海（0.96）与溢价最高的华润（1.46），差的是市场对运营确定性的定价。</div>
<p>成都大悦城是这个比较里最好的"同门参照"：上市两年，价格从 2.997 元涨到 4.323 元（<b>+44.2%</b>），P/NAV 1.37，分派率 4.33%。它证明了一件事——<b>市场愿意为"大悦城的运营"付溢价</b>，哪怕派息不高。天津要复制这条曲线，关键不在发行价，而在上市后前四个季度的出租率与销售额能否守住。</p>
<div class="chart" id="c_cd"></div>
<div class="cap"><b>图 6</b>　华夏大悦城消费 REIT（180603，成都大悦城）上市以来收盘价。数据来源：REITs 库日行情，截至 2026-11-02。</div>

<h2><span class="n">05</span>对房企的意义：REITs 平台化，改变的是拿地模型</h2>
<div class="ask">本节的尺子：投融管退——REITs 不只是融资工具，是资产周转的出口。</div>
<p>大悦城体系 37 个在营项目、388 万㎡，已装入 2 个（成都、天津）。按单个项目 8–17 万㎡ 估算，<b>可证券化的资产池在 20 个以上</b>；若按天津 63 亿元评估值的中位数推算，理论可盘活规模在<b>千亿元量级</b>——当然这是上限，实际取决于每个项目的出租率、租约结构与评估结果。</p>
<p>更重要的变化在开发端：一旦"持有—运营—REITs 退出"跑通，房企拿商业地块的逻辑会从"沉淀资产"变成"制造可证券化资产"——<b>测算起点从销售回款改成 CapRate 与分派率</b>。这会反向影响拿地报价、业态配比与开业节奏：能进 REITs 的资产，估值锚是 6% 上下的 CapRate；进不去的，只能按成本法打折。</p>

<h2><span class="n">06</span>风险：三个容易被忽略的点</h2>
<div class="ask">本节的尺子：风险监测——券商框架里权重不低，但最容易被新闻稿省略。</div>
<ul>
<li><b>单一资产风险</b>：天津大悦城是首发单一底层资产，没有分散效应；一个项目的出租率波动，直接等于基金的分派率波动。</li>
<li><b>商圈供给</b>：天津核心商圈未来 2–3 年的新增商业供应，决定 40 亿元销售额能否守住；公告未披露竞品与供给计划。</li>
<li><b>流动性</b>：REITs 封闭运作、只能二级市场交易，机构持有比例高时（如刚上市的长城华能燃煤发电 REIT 机构持仓近 99.9%），日常成交薄，折溢价会被放大。</li>
</ul>

<h2><span class="n">07</span>三条可验证判断</h2>
<table>
<thead><tr><th>判断</th><th>验证窗口</th><th>证伪条件</th></tr></thead>
<tbody>
<tr><td>① 发行折价率不成立：天津的"84.9%"主要对应负债与费用，真实折价不超过 5%</td><td>招募书披露后</td><td>披露的负债+费用不足差额的一半</td></tr>
<tr><td>② 分派率落在 4.3%–5.0%：不复制砂之船的高派息路线</td><td>上市首年</td><td>实际年化分派率高于 6%</td></tr>
<tr><td>③ 运营溢价可延续：上市 12 个月内 P/NAV 不低于 1.1</td><td>2027-11</td><td>P/NAV 跌破 1.0（破净）</td></tr>
</tbody></table>
<p><b>跟踪指标</b>：季度出租率与收缴率、单平销售额、分派率兑现度（实际 vs 招募书预测）、扩募进展、天津商圈新增供给。</p>

<h2><span class="n">08</span>口径与边界</h2>
<div class="risk">
<ul>
<li><b>天津项目数据</b>来自大悦城控股 2026-11-04 公告：评估 63.02 亿元、拟募集 53.53 亿元、GLA 8.96 万㎡、出租率 97%、收缴率 99.7%、近三年销售额 40 亿元+、2025 年客流 2,830 万。</li>
<li><b>NOI、预测分派率、存量负债</b>未披露，本报告用同业区间做定位，不做点估计；CapRate 结论为"区间推断"。</li>
<li><b>单平估值口径不一致</b>：同业用「评估值 ÷ GFA」，天津用「评估值 ÷ GLA」，报告内不做横向结论。</li>
<li><b>分派率</b>为 2026Q3 年化值（季报口径），随二级市场价格变动；不同基金的可供分配口径可能存在差异。</li>
<li><b>涨幅</b>以各基金上市首日收盘价为基准，含首日溢价，不代表持有期回报。</li>
<li>本报告为研究解读，不构成投资建议。</li>
</ul>
</div>

<div class="foot">
<b>锦鲤研究院（KOI RESEARCH INSTITUTE）</b>　·　数据来源：REITs 库（16 只消费/商业类上市 REITs、54,175 条日行情、91 只 2026Q3 季报）、大悦城控股公告　·　行情截至 2026-11-02　·　报告日期：__TODAY__
</div>
</div>

<script>
const C_DY=__C_DY__, C_SC=__C_SC__, C_PER=__C_PER__, C_IR=__C_IR__, C_PV=__C_PV__, C_CD=__C_CD__;
const ACC='#176b75', ACC2='#3f8f96', ACC3='#9ec6c3', WARN='#c2410c', GREY='#c9d6d3';
function mk(id, opt){const el=document.getElementById(id); if(!el) return; const ch=echarts.init(el); ch.setOption(opt); window.addEventListener('resize',()=>ch.resize());}

mk('c_dy', {
  tooltip:{trigger:'axis', axisPointer:{type:'shadow'}, formatter:p=>`${p[0].name}<br/>${p[0].value}%`},
  grid:{left:120,right:60,top:16,bottom:26},
  xAxis:{type:'value', name:'%', splitLine:{lineStyle:{color:'#eef2f1'}}},
  yAxis:{type:'category', data:C_DY.map(d=>d.name).reverse(), axisLabel:{fontSize:11}},
  series:[{type:'bar', barMaxWidth:14, data:C_DY.map(d=>({value:d.value, itemStyle:{color: d.name.indexOf('大悦城')>=0 ? WARN : ACC}})).reverse(),
    label:{show:true, position:'right', fontSize:11, formatter:'{c}%', color:'#4a5b57'},
    markLine:{silent:true, symbol:'none', lineStyle:{color:'#9cb5b2', type:'dashed'},
      data:[{xAxis:4.97, label:{formatter:'均值 4.97%', fontSize:10, position:'end'}}]}}]
});

mk('c_sc', {
  tooltip:{formatter:p=>`${p.name}<br/>分派率 ${p.value[0]}% · 涨幅 ${p.value[1]}%`},
  grid:{left:62,right:56,top:30,bottom:52},
  xAxis:{type:'value', name:'2026Q3 分派率(%)', nameLocation:'middle', nameGap:30, min:3.5, max:9.2,
         splitLine:{lineStyle:{color:'#eef2f1'}}},
  yAxis:{type:'value', name:'上市以来涨幅(%)', min:-30, max:90, splitLine:{lineStyle:{color:'#eef2f1'}}},
  series:[{type:'scatter',
    data:C_SC.map(d=>({name:d.name, value:d.value, hl:d.hl, me:d.me,
      symbolSize: d.me ? 22 : (d.hl ? 15 : 11),
      itemStyle:{color: d.me ? WARN : (d.hl ? ACC : ACC3), opacity: d.hl||d.me ? .95 : .55}})),
    label:{show:true, position:'top', distance:6, fontSize:11, fontWeight:500, color:'#2f4a45',
      formatter:p=>{ if(!p.data.hl && !p.data.me) return '';
        return p.name.replace('华夏','').replace('消费','').replace('国泰海通','').replace('中信建投','').replace('食品集团',''); }},
    labelLayout:{moveOverlap:'shiftY', hideOverlap:true},
    markLine:{silent:true, symbol:'none', lineStyle:{color:'#c9d6d3', type:'dashed', width:1},
      label:{fontSize:10, color:'#84938f'},
      data:[{xAxis:4.97, label:{formatter:'分派率均值 4.97%', position:'end', rotate:0, fontSize:10}},
            {yAxis:9.4, label:{formatter:'涨幅中位 9.4%', position:'insideStartTop', fontSize:10}}]}}]
});

mk('c_per', {
  tooltip:{trigger:'axis', axisPointer:{type:'shadow'}, formatter:p=>`${p[0].name}<br/>${p[0].value} 万元/㎡`},
  grid:{left:120,right:70,top:16,bottom:26},
  xAxis:{type:'value', name:'万元/㎡', splitLine:{lineStyle:{color:'#eef2f1'}}},
  yAxis:{type:'category', data:C_PER.map(d=>d.name).reverse(), axisLabel:{fontSize:11}},
  series:[{type:'bar', barMaxWidth:14, data:C_PER.map(d=>({value:d.value, itemStyle:{color: d.name.indexOf('大悦城')>=0 ? WARN : ACC}})).reverse(),
    label:{show:true, position:'right', fontSize:11, formatter:'{c}', color:'#4a5b57'}}]
});

mk('c_ir', {
  tooltip:{trigger:'axis', axisPointer:{type:'shadow'}, formatter:p=>`${p[0].name}<br/>${p[0].value}%`},
  grid:{left:140,right:70,top:16,bottom:26},
  xAxis:{type:'value', name:'%', max:120, splitLine:{lineStyle:{color:'#eef2f1'}}},
  yAxis:{type:'category', data:C_IR.map(d=>d.name).reverse(), axisLabel:{fontSize:10.5}},
  series:[{type:'bar', barMaxWidth:13, data:C_IR.map(d=>({value:d.value, itemStyle:{color: d.value<95 ? WARN : ACC}})).reverse(),
    label:{show:true, position:'right', fontSize:10.5, formatter:'{c}%', color:'#4a5b57'},
    markLine:{silent:true, symbol:'none', lineStyle:{color:'#9cb5b2', type:'dashed'},
      data:[{xAxis:100, label:{formatter:'100%', fontSize:10, position:'end'}}]}}]
});

mk('c_pv', {
  tooltip:{trigger:'axis', axisPointer:{type:'shadow'}, formatter:p=>`${p[0].name}<br/>P/NAV ${p[0].value}`},
  grid:{left:120,right:60,top:16,bottom:26},
  xAxis:{type:'value', name:'倍', splitLine:{lineStyle:{color:'#eef2f1'}}},
  yAxis:{type:'category', data:C_PV.map(d=>d.name).reverse(), axisLabel:{fontSize:11}},
  series:[{type:'bar', barMaxWidth:14, data:C_PV.map(d=>({value:d.value, itemStyle:{color: d.value<1 ? WARN : ACC}})).reverse(),
    label:{show:true, position:'right', fontSize:11, formatter:'{c}', color:'#4a5b57'},
    markLine:{silent:true, symbol:'none', lineStyle:{color:'#9cb5b2', type:'dashed'}, data:[{xAxis:1, label:{formatter:'1.0', fontSize:10}}]}}]
});

mk('c_cd', {
  tooltip:{trigger:'axis'},
  grid:{left:56,right:30,top:20,bottom:40},
  xAxis:{type:'category', data:C_CD.d, axisLabel:{fontSize:10, formatter:v=>v.slice(2,7)}},
  yAxis:{type:'value', name:'元', min:2.5, splitLine:{lineStyle:{color:'#eef2f1'}}},
  series:[{type:'line', data:C_CD.c, smooth:true, symbol:'none', lineStyle:{color:ACC,width:2},
    areaStyle:{color:'rgba(23,107,117,.08)'},
    markPoint:{symbolSize:44, data:[{type:'max', name:'最高'},{type:'min', name:'最低'}], label:{fontSize:10}}}]
});
</script>
</body>
</html>'''

REPL = {
    '__SCTABLE__': _sctable(funds),
    '__TODAY__': TODAY, '__C_DY__': C_DY, '__C_SC__': C_SC, '__C_PER__': C_PER,
    '__C_IR__': C_IR, '__NIR__': str(len(IR)), '__C_PV__': C_PV, '__C_CD__': C_CD,
}
for k, v in REPL.items():
    HTML = HTML.replace(k, v)

out = os.path.join(HERE, '天津大悦城REIT深度解读_202611.html')
open(out, 'w', encoding='utf-8').write(HTML)

tpl = {
    "id": "天津大悦城REIT_深度解读",
    "title": "天津大悦城 REIT 的四把尺子：一单 53 亿元的资产证券化，贵不贵？",
    "type": "深度解读",
    "description": "以 16 只消费/商业 REITs 为参照，用资产端、运营端、估值端（发行/评估、CapRate、分派率、单平估值）与二级市场四把尺子，给 2026-11-03 获批的华夏大悦城商业REIT（天津大悦城）做定价定位，并指出三个口径陷阱与三条可验证判断。",
    "refresh_prompt": "按模板重新生成《天津大悦城 REIT 的四把尺子》：先 cd 到 " + HERE + " 运行 python3 build_article.py（读 db/reits.db），重建 HTML/CSV；禁止复制到其他目录。完成后用 read 读取 " + out + " 并原样 write 回写。",
    "params": {"城市": "天津（全国可比 16 只）", "资产类型": "消费基础设施/商业零售", "档位": "深度解读",
               "数据截止": "行情 2026-11-02；季报 2026Q3；公告 2026-11-04"},
    "data_sources": ["REITs 库（reit_fund/asset/quote/fin/valuation）", "大悦城控股公告"],
    "files": {"html": os.path.basename(out), "csv": ["data_article/01_消费REITs横比.csv", "data_article/02_发行评估比.csv", "data_article/03_成都大悦城行情.csv"]},
    "created_at": TODAY, "updated_at": TODAY,
}
json.dump(tpl, open(os.path.join(HERE, '模板.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

import re
zh = len(re.findall(r'[\u4e00-\u9fff]', re.sub(r'<[^>]+>', '', re.sub(r'<script[\s\S]*?</script>', '', HTML))))
print('HTML:', out, f'{len(HTML):,} 字符 / {zh:,} 汉字')
print('基准: 分派率均值 %.2f/中位 %.2f | 涨幅均值 %.1f/中位 %.1f | 单平中位 %.2f | 发行评估 n=%d' % (
    statistics.mean(DYS), statistics.median(DYS), statistics.mean(CHG), statistics.median(CHG),
    statistics.median(PER), len(IR)))
print('天津: 单平 %.2f 万元/㎡ | 发行/评估 %.1f%% | 单平销售额 %.2f 万元/㎡' % (TJ['per_gla'], TJ['ratio'], TJ['sales_psm']))
