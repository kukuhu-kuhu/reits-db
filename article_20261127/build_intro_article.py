#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_intro_article.py — 《把中国公募 REITs 装进一张表》介绍文章（自包含 HTML，图片 base64 内嵌）

用法：python3 REITs/article_20261127/build_intro_article.py
读：assets/*.png（真实站点截图与终端输出截图）
写：REITs/article_20261127/REITs数据库介绍_20261127.html（单文件，可离线打开/外发）
"""
import base64
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
OUT = os.path.join(HERE, "REITs数据库介绍_20261127.html")

FIG = {
    "01": ("01_site_home.png", "数据库首页：六个看板入口，一行写明口径与截止日（行情 2026-11-27｜季报 2026Q3）"),
    "02": ("02_quarterly.png", "季报看板下半部分：商业不动产 2026Q3 明细（单位亿元）与四季度分派率序列"),
    "03": ("03_yield.png", "按业态看分派率分布：条形为中位数，浅色是 25–75 分位区间（样本 89 只）"),
    "04": ("04_pnav.png", "P/NAV 校验：披露 NAV 对比最新收盘价，标出极端偏离的 6 只"),
    "05": ("05_assets.png", "资产明细：97 只基金的 196 个底层资产，面积/估值/CapRate/出租率同表"),
    "06": ("06_card.png", "单只基金研究卡：资产—运营—估值—行情压成一页（508600 汇添富上海地产）"),
    "07": ("07_terminal.png", "从快照重建数据库（71,684 行）并直接查一条，全部是真实运行输出"),
    "08": ("08_github.png", "开源仓库：代码 MIT、数据与文档 CC BY 4.0"),
}


def b64(name):
    with open(os.path.join(ASSETS, name), "rb") as f:
        return base64.b64encode(f.read()).decode()


def fig(k):
    name, cap = FIG[k]
    return (f'<figure><img src="data:image/png;base64,{b64(name)}" alt="{cap}">'
            f'<figcaption><b>图 {k}</b>{cap}</figcaption></figure>')


HTML = """<!DOCTYPE html>
<html lang="zh-CN"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>把中国公募 REITs 装进一张表 · 锦鲤研究院</title>
<style>
:root{
  --ink:#2b2419;--ink2:#3a3125;--ink3:#6b6154;--ink4:#9a9082;
  --bg:#f6f4ef;--card:#fff;--line:#e4ded2;--line2:#eee9df;
  --gold:#b8860b;--gold2:#8a6508;--teal:#176b75;
}
*{margin:0;padding:0;box-sizing:border-box}
body{background:var(--bg);color:var(--ink);line-height:1.85;font-size:16px;
  font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Noto Sans SC","Microsoft YaHei",sans-serif;
  -webkit-font-smoothing:antialiased}
a{color:var(--teal);text-decoration:none;border-bottom:1px solid rgba(23,107,117,.35)}
a:hover{color:var(--gold2);border-color:var(--gold)}
.wrap{max-width:880px;margin:0 auto;padding:0 26px}

/* 头部 */
header.top{background:#fff;border-bottom:1px solid var(--line)}
header.top .wrap{display:flex;align-items:center;height:56px}
.brand{font-weight:800;letter-spacing:.5px}
.brand span{font-size:9.5px;letter-spacing:2.6px;color:var(--ink4);font-weight:600;margin-left:8px}
header.top .r{margin-left:auto;font-size:12.5px;color:var(--ink4)}

.hero{padding:46px 0 30px;border-bottom:1px solid var(--line2)}
.kicker{font-size:11px;letter-spacing:3px;color:var(--gold);font-weight:800}
h1{font-size:38px;line-height:1.28;font-weight:800;letter-spacing:.4px;margin:12px 0 14px}
.dek{font-size:17px;color:var(--ink3);max-width:760px}
.byline{margin-top:20px;font-size:12.5px;color:var(--ink4);display:flex;gap:14px;flex-wrap:wrap}
.byline b{color:var(--ink3);font-weight:600}

/* 目录 */
.toc{margin:26px 0 0;background:#fffdf7;border:1px solid var(--line);border-radius:10px;padding:16px 20px}
.toc div{font-size:11px;letter-spacing:2px;color:var(--gold);font-weight:700;margin-bottom:8px}
.toc ol{margin:0;padding-left:20px;font-size:13.5px;color:var(--ink3);line-height:2}
.toc a{border:none}

section{padding:34px 0;border-bottom:1px solid var(--line2)}
h2{font-size:23px;font-weight:800;margin:0 0 6px;display:flex;align-items:baseline;gap:10px}
h2:before{content:"";width:5px;height:19px;background:var(--gold);border-radius:2px;transform:translateY(2px)}
h3{font-size:17.5px;font-weight:750;margin:26px 0 8px}
p{margin:12px 0}
.small{font-size:13.5px;color:var(--ink3)}

/* 数字条 */
.strip{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:var(--line);
  border:1px solid var(--line);border-radius:10px;overflow:hidden;margin:22px 0}
.strip div{background:#fff;padding:16px 14px}
.strip b{display:block;font-size:26px;font-weight:800;line-height:1.2}
.strip span{font-size:11.5px;color:var(--ink4)}

/* 表格 */
table{width:100%;border-collapse:collapse;margin:18px 0;font-size:14px;background:#fff;
  border:1px solid var(--line);border-radius:10px;overflow:hidden}
th,td{padding:10px 13px;text-align:left;border-bottom:1px solid var(--line2);vertical-align:top}
th{background:#faf8f2;font-size:12.5px;font-weight:700;color:var(--ink3);letter-spacing:.3px}
tr:last-child td{border-bottom:none}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
code{background:#f1eee6;border:1px solid var(--line);border-radius:4px;padding:1px 5px;
  font-size:13px;font-family:"SF Mono",Menlo,Consolas,monospace;color:#4a3f2e}
pre{background:#0f1418;color:#d7e0e6;border-radius:10px;padding:16px 18px;overflow:auto;
  font:13px/1.65 "SF Mono",Menlo,Consolas,monospace;margin:16px 0}
pre .c{color:#8ad6b0}

/* 图 */
figure{margin:26px 0}
figure img{width:100%;display:block;border:1px solid var(--line);border-radius:10px;
  box-shadow:0 8px 28px rgba(43,36,25,.07)}
figcaption{font-size:12.5px;color:var(--ink4);margin-top:10px;line-height:1.7}
figcaption b{color:var(--gold);margin-right:7px;font-weight:700}

/* 提示框 */
.note{background:#fff;border:1px solid var(--line);border-left:4px solid var(--gold);
  border-radius:0 10px 10px 0;padding:14px 18px;margin:20px 0;font-size:14.5px;color:var(--ink2)}
.note b{color:var(--gold2)}
.warn{border-left-color:#b4533b}
.warn b{color:#b4533b}
.quote{font-size:19px;line-height:1.7;color:var(--ink2);border-left:3px solid var(--teal);
  padding:6px 0 6px 18px;margin:24px 0;font-weight:600}

footer{padding:34px 0 60px;font-size:12.5px;color:var(--ink4)}
footer .sig{font-weight:800;color:var(--ink3);font-size:13.5px;letter-spacing:.5px;margin-bottom:6px}
footer p{margin:6px 0}

@media (max-width:720px){
  h1{font-size:28px}.dek{font-size:15.5px}
  .strip{grid-template-columns:repeat(2,1fr)}
  body{font-size:15px}
}
</style></head>
<body>

<header class="top"><div class="wrap">
  <div class="brand">锦鲤研究院<span>KOI RESEARCH INSTITUTE</span></div>
  <div class="r"><a href="/reits/" style="border:none;color:var(--ink4)">← 返回 REITs 数据库</a></div>
</div></header>

<div class="wrap">
<div class="hero">
  <div class="kicker">C-REITS · 数据产品</div>
  <h1>把中国公募 REITs<br>装进一张表</h1>
  <div class="dek">143 只基金、196 个底层资产、56,029 行日行情。每个数字都能回到招募说明书与季报的原文页——这是我们做 REITs 研究的地基，现在开源了。</div>
  <div class="byline">
    <span><b>数据截止</b> 行情 2026-11-27 ｜ 季报 2026Q3 ｜ 公告 2026-11-28</span>
    <span><b>口径</b> 全部为公开披露值，抽取后逐数回验</span>
  </div>

  <div class="toc">
    <div>目录</div>
    <ol>
      <li><a href="#what">它长什么样</a></li>
      <li><a href="#db">一张表里装了什么</a></li>
      <li><a href="#use">四种用法：横比、逐季、单只、折溢价</a></li>
      <li><a href="#how">数据是怎么长出来的</a></li>
      <li><a href="#rules">五条口径铁律</a></li>
      <li><a href="#gap">它做不到什么</a></li>
      <li><a href="#open">开源与获取方式</a></li>
    </ol>
  </div>
</div>

<section id="what">
<h2>一、它长什么样</h2>
<p>先看首页。六个入口对应六种看法：从全市场排序，到单只基金的资产、运营、分派、估值、行情、公告一页看完。点开即用，不需要登录，也不需要下载任何东西。</p>
__FIG01__
<p>页面顶部固定写着三件事——<b>行情截止哪天、季报截止哪期、基金信息更新到哪天</b>。这不是装饰：REITs 的季报披露期跨度有一个多月，不同基金的"最新一期"并不同步，不写截止日就没法比。</p>
</section>

<section id="db">
<h2>二、一张表里装了什么</h2>
<p>库是 SQLite，十几张表，关系是「基金 → 底层资产 → 季度运营 / 财务 → 日行情 → 公告原文」。核心的几张：</p>

<table>
<thead><tr><th>表</th><th class="n">行数</th><th class="n">覆盖</th><th>装的是什么</th></tr></thead>
<tbody>
<tr><td><code>reit_fund</code></td><td class="n">143</td><td class="n">—</td><td>基金主数据与状态机：100 已上市 / 42 申报 / 1 发售中</td></tr>
<tr><td><code>reit_asset</code></td><td class="n">196</td><td class="n">97 只</td><td>底层资产：面积、评估值、Cap Rate、出租率、租金、主力租户</td></tr>
<tr><td><code>reit_asset_hist</code></td><td class="n">561</td><td class="n">88 只</td><td>三年出租率 / 租金 / 收缴率（招募书经营情况表）</td></tr>
<tr><td><code>reit_quote</code></td><td class="n">56,029</td><td class="n">100 只</td><td>日行情 2021-06-21 ~ 2026-11-27，含换手率与溢价率</td></tr>
<tr><td><code>reit_doc</code></td><td class="n">10,403</td><td class="n">101 只</td><td>公告索引：招募书 / 季报 / 年报 / 上市公告 / 分红 / 扩募</td></tr>
<tr><td><code>reit_fin</code> · <code>reit_ops</code></td><td class="n">322 + 322</td><td class="n">91 只</td><td>季报财务（收入 / EBITDA / 可供分配 / 分派率）与运营指标</td></tr>
<tr><td><code>reit_forecast</code></td><td class="n">56</td><td class="n">32 只</td><td>招募书预测分派率（2026 / 2027），用来做"预测 vs 兑现"</td></tr>
<tr><td><code>reit_index</code></td><td class="n">1,251</td><td class="n">—</td><td>中证 REITs（收盘）指数 932006</td></tr>
</tbody></table>

<div class="strip">
  <div><b>100</b><span>已上市基金</span></div>
  <div><b>196</b><span>底层资产</span></div>
  <div><b>56,029</b><span>日行情</span></div>
  <div><b>100</b><span>研究卡</span></div>
</div>

<p class="small">另外还有 508 份公告全文（7,255 万字）进了全文索引，可以按关键词反查原文段落——抽取出来的数字对不上时，最后一步总是回到这里核对。</p>
</section>

<section id="use">
<h2>三、四种用法</h2>

<h3>1. 全市场横比：先看分派率的分布</h3>
<p>把 89 只基金最新一期季报的年化分派率按业态排开，能看到一条很陡的阶梯：交通 10.93%、能源 8.71%，然后断层式掉到商业不动产 6.09%、园区 5.77%、保障房 3.30%。</p>
__FIG03__

<div class="note warn">
<p><b>这里有个最容易踩的坑。</b>交通和能源属于特许经营权类，它们的"分派率"里含着本金返还（特许经营权到期资产归零），10.93% 不是"更便宜的同类资产"，而是另一种东西。真正能横向比的是产权类内部：商业不动产 6.09% vs 园区 5.77% vs 保障房 3.30%。</p>
<p>所以我们所有分表都按类别拆开，禁止跨类求和、禁止跨类排序。这条写进了库的门控，不靠自觉。</p>
</div>

<h3>2. 逐季看运营：谁在掉、谁在爬</h3>
<p>REITs 的季报很薄，但足够回答"这个季度经营变好还是变差"。看板下半部分把商业不动产 7 只的 Q3 明细摊开：收入、可供分配、年化分派率、出租率、租金单价、收缴率；再往下是 71 只基金的四季序列，能看出同一只基金的分派是否稳定——比如国泰海通砂之船 8.58%、汇添富上海地产 7.47%、中信建投首农 6.68%，同一业态内也差出近 2 个百分点。</p>
__FIG02__
<p class="small">注意表里最后一行：华夏保利（508605）7 月 28 日才成立，Q3 只有成立期数据，收入不足百万，分派率、出租率全是"—"——这不是运营差，是口径上只有几周。这种注记必须和数字一起出现，否则读者一定误读。</p>

<h3>3. 单只全景：一页看完一只基金</h3>
<p>研究单只基金时，最烦的是在招募书、季报、年报、行情软件之间来回跳。研究卡把它压成一页：</p>
__FIG06__
<p>以 508600 汇添富上海地产为例，一页里能读到：两个资产（鼎博大厦 19.17 亿、鼎保大厦 17.72 亿，合计 36.89 亿）、Cap Rate 5.31–5.60%、2026Q3 出租率 99.64%、年化分派率 7.47%（比招募书预测 4.75% 高 2.72 个百分点）、P/NAV 0.86、上市以来 −21.7%。</p>
<p>下面那三条三年出租率最能说明问题：鼎保大厦 98.0 → 99.1 → 100.0，一路满租；鼎博大厦 23.7 → 57.0 → 99.3，是典型的爬坡资产。同样是"99% 出租率"，一个是稳态，一个是刚爬上来——只看最新一期的数字，这两者没有区别。</p>

<h3>4. 折溢价：NAV 与价格的距离</h3>
<p>65 只基金有年报披露的期末份额净值，拿它跟最新收盘价一比，就是 P/NAV。中位数 1.035，说明整体上价格略高于账面净资产；但有 6 只偏离超过 50%。</p>
__FIG04__
<div class="note">
<p><b>读这个数字之前，先看时点差。</b>NAV 是 2025-12-31 的，价格是 2026-11-27 的，中间隔了 11 个月。期间分红会直接降低 NAV，使 P/NAV 被动抬高——所以"溢价 65%"更可能意味着"NAV 该更新了"，而不是"贵了 65%"。这也是我们下一步要补的洞：从 2026Q3 季报抽一版 <code>quarterly_nav</code>，把两个口径分列。</p>
</div>
</section>

<section id="how">
<h2>四、数据是怎么长出来的</h2>
<p>三条原则：<b>免费源</b>、<b>原文回验</b>、<b>缺就显示"—"</b>。</p>
<p>抓取走公开接口：东方财富的基金公告与行情接口、中证指数官网。抽取走大模型，但每个数字都要回原文验证——把抽到的值放回 PDF 原文里搜，容忍"万元↔亿元"换算和千分位差异；搜不到就把字段置空、标 <code>needs_review</code>，<b>不猜、不估算</b>。</p>

<pre><span class="c"># 一条命令更新（主数据 → 合并 → 入库 → 门控）</span>
bash sync_reits.sh --master
<span class="c"># 每日：公告 + 增量行情 + 门控</span>
bash sync_reits.sh --daily</pre>

<p>数据按层分频更新：主数据周频 + 事件驱动（新申报、新上市当天可见），公告与行情工作日更新，季报在披露窗口补齐，指数按需。每次进库都要过 <b>9 条结构门控</b>（状态机、六位代码、外键、简称重复……）和 <b>20 项体检</b>（交易日历、OHLC 自洽、公告去重、list_date 与行情首日一致……）。</p>
<p>下面是真实的操作演示：从仓库自带的快照重建整个库（71,684 行，约 11MB），然后直接查一条。</p>
__FIG07__

<p>资产维度也做了同样的处理：招募书里的面积、评估值、Cap Rate、出租率、租户集中度，抽成结构化字段，并且每条都带 <code>source_doc</code>，能追到是哪一份 PDF、哪一页。</p>
__FIG05__
</section>

<section id="rules">
<h2>五、五条口径铁律</h2>
<p>这些不是方法论的漂亮话，每一条都是被数字坑过之后写下来的：</p>
<table>
<thead><tr><th>铁律</th><th>为什么</th></tr></thead>
<tbody>
<tr><td><b>产权类 ≠ 特许经营权类</b></td><td>高速/能源分派率含本金返还（10%+），与园区/保障房（3–6%）不可同表排序</td></tr>
<tr><td><b>分派率 = 可供分配 ÷ 市值</b></td><td>破发会抬高名义分派率，不等于运营改善；写结论必须把两者拆开</td></tr>
<tr><td><b>抽完必回验</b></td><td>数字必须能在原文找到；回验失败置空，不做二次推测</td></tr>
<tr><td><b>缺的显示「—」</b></td><td>免费源拿不到的，不估算、不借数、不用同业均值代填</td></tr>
<tr><td><b>口径三件套</b></td><td>估值写"评估基准日"、出租率写"期末/年度"、分派率写"年化/累计 + 市值口径"</td></tr>
</tbody></table>

<div class="quote">一个数据库的价值不在于它有多少行，而在于每个数字在被质疑时，你能否三步之内回到原文。</div>
</section>

<section id="gap">
<h2>六、它做不到什么</h2>
<p>把缺口摆出来，比把覆盖度吹大有用：</p>
<table>
<thead><tr><th>缺口</th><th>现状</th><th>原因</th></tr></thead>
<tbody>
<tr><td>解禁表</td><td class="n">16 / 100</td><td>上市公告表述不统一（"为 / ：/ 无限售安排"），正则覆盖不了</td></tr>
<tr><td>WALE</td><td class="n">0 / 100</td><td>商业不动产季报不披露，只有园区类有</td></tr>
<tr><td>三年运营趋势</td><td class="n">88 / 100</td><td>未覆盖的多为高速/能源——业态本身没有出租率，属于"不适用"</td></tr>
<tr><td>P/NAV 口径</td><td class="n">65 只 @2025-12-31</td><td>年报 NAV 滞后 11 个月；中债日频 NAV 需付费授权</td></tr>
<tr><td>公告 PDF</td><td class="n">不对外分发</td><td>著作权归基金管理人，只保留索引与直链</td></tr>
</tbody></table>
<p class="small">字段自检的现状是 12 项完整、6 项部分、2 项缺失（WALE 与解禁表）。这个分数不好看，但它诚实。</p>
</section>

<section id="open">
<h2>七、开源与获取方式</h2>
<p>整套东西已经开源：代码 MIT，数据、研究卡与文档 CC BY 4.0。仓库不含数据库文件与 PDF 原件（版权与体积），但带了两期表级快照，克隆下来一条命令就能重建库。</p>
__FIG08__
<table>
<thead><tr><th>内容</th><th>说明</th></tr></thead>
<tbody>
<tr><td>仓库</td><td><a href="https://github.com/kukuhu-kuhu/reits-db">github.com/kukuhu-kuhu/reits-db</a>（Public · 191 文件 · 20MB）</td></tr>
<tr><td>在线看板</td><td><a href="https://estate.orangewiki.cn/reits/">estate.orangewiki.cn/reits/</a>（6 个看板，无需登录）</td></tr>
<tr><td>复现数据库</td><td><code>python3 pipeline/import_raw.py</code> → 11MB / 71,684 行</td></tr>
<tr><td>体检</td><td><code>check_invariants.py</code>（9 条门控）+ <code>audit.py</code>（20 项）</td></tr>
</tbody></table>
<p>如果你也在做 REITs 研究，欢迎直接拿去用、也欢迎挑错——尤其是那些"回验失败被置空"的字段，补上一个就少一个洞。</p>
</section>

<footer>
<div class="sig">锦鲤研究院 · KOI RESEARCH INSTITUTE</div>
<p>数据截止：行情 2026-11-27 ｜ 季报 2026Q3 ｜ 公告 2026-11-28（预披露）｜ 基金主数据 2026-11-27</p>
<p>口径：分派率为季报披露的年化现金流分派率（市值口径）；出租率为季报期末值；估值写评估基准日；P/NAV 的 NAV 为 2025 年报「期末基金份额净值」（基准日 2025-12-31）。</p>
<p>数据来自公开渠道（东方财富公告与行情镜像、中证指数、各基金招募说明书与定期报告），可能存在抽取误差或滞后，<b>不构成投资建议</b>。</p>
<p>代码 MIT ｜ 数据与文档 CC BY 4.0 ｜ 仓库：github.com/kukuhu-kuhu/reits-db</p>
</footer>
</div>
</body></html>
"""


def main():
    html = HTML
    for k in FIG:
        html = html.replace(f"__FIG{k}__", fig(k))
    # 未替换的占位符报错
    left = re.findall(r"__FIG\d+__", html)
    assert not left, f"未替换的占位符: {left}"
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(html)
    print("written", OUT, f"{os.path.getsize(OUT)/1e6:.2f}MB")


if __name__ == "__main__":
    main()
