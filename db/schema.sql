-- REITs 数据库 schema v0.1（2026-11-02）
-- 口径：一只基金 = 一行 reit_fund；一基金可有多只底层资产
-- 状态机：filing → review → registered → offering → established → listed → delisted（历史见 reit_event）

PRAGMA journal_mode=WAL;

-- ============ 1. 基金主数据 ============
CREATE TABLE IF NOT EXISTS reit_fund (
    fund_code       TEXT PRIMARY KEY,          -- 六位代码；申报中无代码时用 'P'+hash
    exchange        TEXT,                      -- SH / SZ
    short_name      TEXT NOT NULL,
    full_name       TEXT,
    former_names    TEXT,                      -- 曾用名，'；'分隔
    reits_type      TEXT,                      -- 基础设施REITs / 商业不动产REITs
    category        TEXT,                      -- 归一类别（交通/能源/园区/仓储/消费/保租房/数据中心/市政环保/水利/文旅/商业不动产）
    asset_type      TEXT,                      -- 细分资产类型（原文）
    manager         TEXT,
    sponsor         TEXT,                      -- 原始权益人
    issue_date      TEXT,
    establish_date  TEXT,
    list_date       TEXT,
    issue_size_yi   REAL,
    status          TEXT NOT NULL DEFAULT 'filing'
                    CHECK (status IN ('filing','review','registered','offering','established','listed','delisted')),
    status_date     TEXT,                      -- 状态变更日
    province        TEXT,
    city            TEXT,
    is_extension    INTEGER DEFAULT 0,         -- 是否扩募
    source          TEXT,                      -- 主源标记
    first_seen      TEXT,
    last_seen       TEXT,
    needs_review    INTEGER DEFAULT 0,
    note            TEXT
);
CREATE INDEX IF NOT EXISTS idx_fund_status ON reit_fund(status);
CREATE INDEX IF NOT EXISTS idx_fund_cat ON reit_fund(category);

-- ============ 2. 底层资产 ============
CREATE TABLE IF NOT EXISTS reit_asset (
    asset_id        TEXT PRIMARY KEY,          -- md5(fund_code|asset_name)[:16]
    fund_code       TEXT NOT NULL REFERENCES reit_fund(fund_code),
    asset_name      TEXT NOT NULL,
    city            TEXT,
    province        TEXT,
    asset_type      TEXT,
    gfa_m2          REAL,                      -- 建筑面积
    rentable_m2     REAL,                      -- 可租面积
    land_m2         REAL,
    no_units        INTEGER,                   -- 套数/车位等
    valuation_yi    REAL,                      -- 评估值（亿元）
    valuation_date  TEXT,
    cap_rate        REAL,                      -- 资本化率（%）
    occupancy       REAL,                      -- 出租率（%）
    wale_years      REAL,                      -- 加权平均剩余租期（年）
    rent_psm        REAL,                      -- 租金（元/㎡/月）
    anchor_tenant   TEXT,
    lease_expiry    TEXT,                      -- 租约到期分布（JSON）
    source_doc      TEXT,                      -- reit_doc.doc_id
    first_seen      TEXT,
    last_seen       TEXT,
    needs_review    INTEGER DEFAULT 0,
    note            TEXT
);
CREATE INDEX IF NOT EXISTS idx_asset_fund ON reit_asset(fund_code);

-- ============ 3. 日行情 ============
CREATE TABLE IF NOT EXISTS reit_quote (
    fund_code       TEXT NOT NULL,
    trade_date      TEXT NOT NULL,
    open REAL, high REAL, low REAL, close REAL,
    pct_chg REAL, volume REAL, amount REAL,
    turnover REAL,                             -- 换手率（%）
    premium_nav REAL,                          -- 溢价率（%）
    source          TEXT,
    _loaded_at      TEXT,
    PRIMARY KEY (fund_code, trade_date)
);

-- ============ 4. 中债估值 ============
CREATE TABLE IF NOT EXISTS reit_valuation (
    fund_code       TEXT NOT NULL,
    trade_date      TEXT NOT NULL,
    nav REAL,                                  -- 单位净值/估值
    p_nav REAL,
    p_ffo REAL,
    irr REAL,
    dist_yield_ttm REAL,                       -- 分派率（%）
    source          TEXT,
    _loaded_at      TEXT,
    PRIMARY KEY (fund_code, trade_date)
);

-- ============ 5. 定期报告财务 ============
CREATE TABLE IF NOT EXISTS reit_fin (
    fund_code       TEXT NOT NULL,
    period          TEXT NOT NULL,             -- 2026Q3 / 2026A
    revenue         REAL,                      -- 万元/亿元，见 unit
    ebitda          REAL,
    noi             REAL,
    distributable   REAL,                      -- 可供分配金额
    dist_per_unit   REAL,
    dist_yield_ann  REAL,                      -- 年化现金流分派率（%）
    annualized      INTEGER DEFAULT 1,         -- 是否年化
    basis           TEXT,                      -- 市值/发行价/NAV
    unit            TEXT DEFAULT '亿元',
    source_doc      TEXT,
    _loaded_at      TEXT,
    PRIMARY KEY (fund_code, period)
);

-- ============ 6. 运营指标 ============
CREATE TABLE IF NOT EXISTS reit_ops (
    fund_code       TEXT NOT NULL,
    period          TEXT NOT NULL,
    asset_id        TEXT,
    occupancy       REAL,
    collect_rate    REAL,                      -- 租金收缴率
    rent_psm        REAL,
    wale_years      REAL,
    tenant_top5     REAL,                      -- 前五大租户占比
    sales_yoy       REAL,                      -- 销售额同比（商业）
    footfall        REAL,                      -- 客流
    membership      REAL,                      -- 会员数
    source_doc      TEXT,
    _loaded_at      TEXT,
    PRIMARY KEY (fund_code, period, asset_id)
);

-- ============ 7. 事件流 ============
CREATE TABLE IF NOT EXISTS reit_event (
    event_id        TEXT PRIMARY KEY,          -- md5(fund_code|date|type|title)[:16]
    fund_code       TEXT,
    event_date      TEXT,
    event_type      TEXT,                      -- 申报/受理/问询/注册/发售/成立/上市/扩募/分红/解禁/退市/运营
    title           TEXT,
    detail          TEXT,
    amount_yi       REAL,
    source_url      TEXT,
    _loaded_at      TEXT
);
CREATE INDEX IF NOT EXISTS idx_event_fund ON reit_event(fund_code, event_date);

-- ============ 8. 公告与文件（溯源层） ============
CREATE TABLE IF NOT EXISTS reit_doc (
    doc_id          TEXT PRIMARY KEY,          -- md5(url)[:16]
    fund_code       TEXT,
    doc_type        TEXT,                      -- 招募书/季报/年报/上市公告/分红/扩募/其他
    title           TEXT,
    url             TEXT UNIQUE,
    local_path      TEXT,
    published_at    TEXT,
    pages           INTEGER,
    parsed          INTEGER DEFAULT 0,
    source          TEXT,
    pdf_url         TEXT,                      -- 公告 PDF 直链（东财镜像）
    _loaded_at      TEXT
);
CREATE INDEX IF NOT EXISTS idx_doc_fund ON reit_doc(fund_code, doc_type);

-- ============ 9. 政策 ============
CREATE TABLE IF NOT EXISTS reit_policy (
    policy_id       TEXT PRIMARY KEY,
    policy_date     TEXT,
    issuer          TEXT,                      -- 证监会/发改委/交易所/财政部
    title           TEXT,
    doc_no          TEXT,
    url             TEXT,
    summary         TEXT,
    _loaded_at      TEXT
);

-- ============ 10. 判断沉淀 ============
CREATE TABLE IF NOT EXISTS reit_judgment (
    jid             TEXT PRIMARY KEY,
    fund_code       TEXT,
    claim           TEXT NOT NULL,             -- 判断内容
    basis           TEXT,                      -- 依据
    due_date        TEXT,                      -- 到期日
    falsify         TEXT,                      -- 证伪条件
    status          TEXT DEFAULT 'pending',    -- pending/hit/miss/dropped
    result          TEXT,                      -- 复盘结论
    created_at      TEXT,
    reviewed_at     TEXT
);

-- ============ 11. 变更日志 ============
CREATE TABLE IF NOT EXISTS change_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    change_date     TEXT,
    task            TEXT,
    table_name      TEXT,
    pk              TEXT,
    field           TEXT,
    old_value       TEXT,
    new_value       TEXT,
    source          TEXT
);

-- ============ 12. 同步日志 ============
CREATE TABLE IF NOT EXISTS sync_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at          TEXT,
    task            TEXT,
    status          TEXT,                      -- ok/partial/fail
    rows_affected   INTEGER,
    fail_count      INTEGER DEFAULT 0,
    message         TEXT
);

-- ============ 视图：基金面板 ============
CREATE VIEW IF NOT EXISTS v_fund_panel AS
SELECT f.fund_code, f.short_name, f.category, f.asset_type, f.status, f.province, f.city,
       f.list_date, f.issue_size_yi,
       (SELECT close FROM reit_quote q WHERE q.fund_code=f.fund_code
        ORDER BY trade_date DESC LIMIT 1) AS last_close,
       (SELECT dist_yield_ann FROM reit_fin r WHERE r.fund_code=f.fund_code
        ORDER BY period DESC LIMIT 1) AS last_dist_yield,
       (SELECT occupancy FROM reit_ops o WHERE o.fund_code=f.fund_code
        ORDER BY period DESC LIMIT 1) AS last_occupancy
FROM reit_fund f;

-- ============ 13. 分红/分派 ============
CREATE TABLE IF NOT EXISTS reit_distribution (
    fund_code       TEXT NOT NULL,
    ex_date         TEXT,                      -- 除权日
    record_date     TEXT,                      -- 权益登记日
    pay_date        TEXT,                      -- 派现日
    per_unit        REAL,                      -- 每份分派（元）
    total_yi        REAL,                      -- 分派总额（亿元）
    period          TEXT,                      -- 所属期间
    source_url      TEXT,
    doc_id          TEXT,
    _loaded_at      TEXT,
    PRIMARY KEY (fund_code, ex_date)
);

-- ============ 14. 份额结构 / 扩募 / 解禁 ============
CREATE TABLE IF NOT EXISTS reit_share (
    fund_code       TEXT NOT NULL,
    event_date      TEXT NOT NULL,
    event_type      TEXT NOT NULL,             -- 首发/扩募/战配解禁
    units_mn        REAL,                      -- 份额（百万份）
    ratio           REAL,                      -- 占扩募后比例（%）
    unlock_date     TEXT,                      -- 解禁日
    holder          TEXT,                      -- 持有人/类型
    note            TEXT,
    source_url      TEXT,
    _loaded_at      TEXT,
    PRIMARY KEY (fund_code, event_date, event_type)
);

-- ============ 15. 指数 ============
CREATE TABLE IF NOT EXISTS reit_index (
    index_code      TEXT NOT NULL,             -- 如 932006（中证 REITs 全收益）
    trade_date      TEXT NOT NULL,
    close           REAL,
    pct_chg         REAL,
    source          TEXT,
    _loaded_at      TEXT,
    PRIMARY KEY (index_code, trade_date)
);

-- ============ 视图：相对价值 ============
CREATE VIEW IF NOT EXISTS v_relative_value AS
SELECT f.fund_code, f.short_name, f.category, f.status,
       a.asset_name, a.valuation_yi, a.cap_rate, a.occupancy,
       (SELECT close FROM reit_quote q WHERE q.fund_code=f.fund_code
        ORDER BY trade_date DESC LIMIT 1) AS last_close,
       (SELECT dist_yield_ann FROM reit_fin r WHERE r.fund_code=f.fund_code
        ORDER BY period DESC LIMIT 1) AS dist_yield
FROM reit_fund f LEFT JOIN reit_asset a ON a.fund_code=f.fund_code;

-- ============ 16. 招募书预测（兑现度基准） ============
CREATE TABLE IF NOT EXISTS reit_forecast (
    fund_code       TEXT NOT NULL,
    forecast_year   INTEGER NOT NULL,
    distributable_yi REAL,                     -- 预测可供分配（亿元）
    dist_yield_pct  REAL,                      -- 预测现金流分派率（%）
    valuation_yi    REAL,                      -- 评估值合计
    source_doc      TEXT,
    _loaded_at      TEXT,
    PRIMARY KEY (fund_code, forecast_year)
);

-- ============ 17. 全文（可检索、可核对） ============
CREATE TABLE IF NOT EXISTS reit_fulltext (
    doc_id         TEXT PRIMARY KEY,
    fund_code      TEXT,
    doc_type       TEXT,
    pages          INTEGER,
    chars          INTEGER,
    text           TEXT,
    extracted_at   TEXT
);
CREATE VIRTUAL TABLE IF NOT EXISTS reit_fts USING fts5(
    text, doc_id UNINDEXED, fund_code UNINDEXED, doc_type UNINDEXED,
    tokenize='unicode61'
);

-- ============ 18. 资产三年历史（招募书表1-3） ============
CREATE TABLE IF NOT EXISTS reit_asset_hist (
    fund_code   TEXT NOT NULL,
    asset_id    TEXT NOT NULL,
    year        INTEGER NOT NULL,
    occupancy   REAL,
    rent_psm    REAL,
    collect_rate REAL,
    source_doc  TEXT,
    _loaded_at  TEXT,
    PRIMARY KEY (fund_code, asset_id, year)
);
