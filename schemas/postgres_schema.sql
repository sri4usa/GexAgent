-- GEX Tool — PostgreSQL Schema
-- All tables are append-only. Never UPDATE or DELETE historical records.
-- Written by STATE agent. Read by CALC (backtest), API (analytics, journal).

-- ═══════════════════════════════════════════════════════════════════
-- CORE GEX LOG
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE gex_log (
    id                      BIGSERIAL PRIMARY KEY,
    recorded_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ticker                  VARCHAR(10) NOT NULL,
    session_label           VARCHAR(20) NOT NULL,   -- morning/mid/power_hour
    spot                    NUMERIC(10,4) NOT NULL,
    calculation_mode        CHAR(1) NOT NULL,        -- A/B/C
    provider                VARCHAR(20) NOT NULL,

    -- GEX
    net_gex                 NUMERIC(20,2),
    normalized_gex_score    NUMERIC(8,4),

    -- Flip Levels
    structural_flip         NUMERIC(10,4),
    live_flip               NUMERIC(10,4),
    vol_trigger             NUMERIC(10,4),
    flip_pressure           VARCHAR(10),             -- LOW/MEDIUM/HIGH
    contested_zone_low      NUMERIC(10,4),
    contested_zone_high     NUMERIC(10,4),
    conviction_gap          NUMERIC(10,4),

    -- Key Levels
    primary_call_wall       NUMERIC(10,4),
    primary_put_wall        NUMERIC(10,4),
    gamma_pin               NUMERIC(10,4),
    pin_strength            NUMERIC(6,2),

    -- Regime
    vol_regime              VARCHAR(20),
    regime_confidence       VARCHAR(10),
    greek_dominance_gamma   NUMERIC(5,4),
    greek_dominance_vanna   NUMERIC(5,4),
    greek_dominance_charm   NUMERIC(5,4),
    market_personality      VARCHAR(30),
    vanna_gex_ratio         NUMERIC(8,4),
    vanna_exposure          NUMERIC(20,2),
    charm_exposure          NUMERIC(20,2),

    -- Skew
    put_call_skew_pct       NUMERIC(8,4),
    skew_regime             VARCHAR(30),
    rv_iv_spread            NUMERIC(8,4),

    -- Flow
    delta_pressure_score    NUMERIC(8,4),
    delta_pressure_direction VARCHAR(10),

    -- Confidence
    level_confidence        VARCHAR(10),
    macro_event_flag        VARCHAR(50),
    opex_days               INT,
    opex_week               BOOLEAN,

    -- Meta
    was_published           BOOLEAN DEFAULT TRUE
);

CREATE INDEX idx_gex_log_ticker_time  ON gex_log (ticker, recorded_at DESC);
CREATE INDEX idx_gex_log_session      ON gex_log (session_label, recorded_at DESC);
CREATE INDEX idx_gex_log_personality  ON gex_log (market_personality, recorded_at DESC);
CREATE INDEX idx_gex_log_regime       ON gex_log (vol_regime, recorded_at DESC);


-- ═══════════════════════════════════════════════════════════════════
-- FLIP PRESSURE LOG (includes dampened / unpublished calculations)
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE flip_pressure_log (
    id              BIGSERIAL PRIMARY KEY,
    recorded_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ticker          VARCHAR(10) NOT NULL,
    undamped_flip   NUMERIC(10,4),
    published_flip  NUMERIC(10,4),
    was_published   BOOLEAN,
    pressure_level  VARCHAR(10)     -- LOW/MEDIUM/HIGH
);

CREATE INDEX idx_flip_pressure_ticker_time ON flip_pressure_log (ticker, recorded_at DESC);


-- ═══════════════════════════════════════════════════════════════════
-- TRADE JOURNAL
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE trade_journal (
    id                          BIGSERIAL PRIMARY KEY,
    recorded_at                 TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Trader input
    direction                   VARCHAR(10) NOT NULL,   -- long/short
    notes                       TEXT,

    -- Auto-stamped
    ticker                      VARCHAR(10) NOT NULL,
    session_label               VARCHAR(20),
    entry_price                 NUMERIC(10,4),
    calculation_mode            CHAR(1),
    vol_regime                  VARCHAR(20),
    regime_confidence           VARCHAR(10),
    greek_dominance_primary     VARCHAR(10),
    greek_pct_gamma             NUMERIC(5,4),
    greek_pct_vanna             NUMERIC(5,4),
    greek_pct_charm             NUMERIC(5,4),
    market_personality          VARCHAR(30),
    net_gex_direction           VARCHAR(10),
    normalized_gex_score        NUMERIC(8,4),
    structural_flip             NUMERIC(10,4),
    structural_flip_distance    NUMERIC(10,4),
    live_flip                   NUMERIC(10,4),
    live_flip_distance          NUMERIC(10,4),
    vol_trigger                 NUMERIC(10,4),
    vol_trigger_distance        NUMERIC(10,4),
    delta_pressure_score        NUMERIC(8,4),
    delta_pressure_direction    VARCHAR(10),
    put_call_skew_regime        VARCHAR(30),
    flip_pressure               VARCHAR(10),
    in_contested_zone           BOOLEAN,
    gamma_trap_active           BOOLEAN,
    gamma_trap_strike           NUMERIC(10,4),
    level_confidence            VARCHAR(10),
    level_confidence_reason     TEXT,
    macro_event_flag            VARCHAR(50),
    nearest_pin_strike          NUMERIC(10,4),
    nearest_pin_strength        NUMERIC(6,2),
    nearest_wall_strike         NUMERIC(10,4),
    nearest_wall_type           VARCHAR(30),
    nearest_wall_distance       NUMERIC(10,4),
    expected_move_upper         NUMERIC(10,4),
    expected_move_lower         NUMERIC(10,4),

    -- Outcome (filled on close)
    exit_price                  NUMERIC(10,4),
    exit_at                     TIMESTAMPTZ,
    pnl                         NUMERIC(12,4),
    hold_minutes                INT
);

CREATE INDEX idx_journal_ticker_time    ON trade_journal (ticker, recorded_at DESC);
CREATE INDEX idx_journal_personality    ON trade_journal (market_personality);
CREATE INDEX idx_journal_regime         ON trade_journal (vol_regime);
CREATE INDEX idx_journal_session        ON trade_journal (session_label);
CREATE INDEX idx_journal_mode           ON trade_journal (calculation_mode);


-- ═══════════════════════════════════════════════════════════════════
-- ALERT HISTORY
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE alert_history (
    id           BIGSERIAL PRIMARY KEY,
    fired_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ticker       VARCHAR(10),
    alert_type   VARCHAR(50) NOT NULL,
    color        VARCHAR(20),
    priority     VARCHAR(20),
    message      TEXT,
    context      JSONB
);

CREATE INDEX idx_alert_ticker_time ON alert_history (ticker, fired_at DESC);
CREATE INDEX idx_alert_type        ON alert_history (alert_type, fired_at DESC);


-- ═══════════════════════════════════════════════════════════════════
-- PROVIDER EVENT LOG
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE provider_event_log (
    id           BIGSERIAL PRIMARY KEY,
    recorded_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    event_type   VARCHAR(30),    -- FAILOVER, RATE_LIMIT, HEALTH_CHECK_FAIL, RECOVERY
    from_provider VARCHAR(20),
    to_provider  VARCHAR(20),
    reason       TEXT,
    rate_at_event INT
);


-- ═══════════════════════════════════════════════════════════════════
-- BACKTEST GEX LOG (separate from live — Polygon.io reconstructions)
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE backtest_gex_log (
    -- Same columns as gex_log plus:
    LIKE gex_log INCLUDING ALL,
    backtest_run_id  VARCHAR(50),    -- identifies which reconstruction run
    data_source      VARCHAR(20)     -- "polygon", "session_replay"
);

CREATE INDEX idx_backtest_ticker_time ON backtest_gex_log (ticker, recorded_at DESC);
CREATE INDEX idx_backtest_run         ON backtest_gex_log (backtest_run_id);


-- ═══════════════════════════════════════════════════════════════════
-- SESSION METADATA (one row per trading session)
-- ═══════════════════════════════════════════════════════════════════

CREATE TABLE session_log (
    id              BIGSERIAL PRIMARY KEY,
    session_date    DATE NOT NULL,
    session_type    VARCHAR(20),     -- morning/mid/power_hour
    ticker          VARCHAR(10),
    opened_above_flip  BOOLEAN,
    closed_above_flip  BOOLEAN,
    vol_regime_dominant VARCHAR(20),
    personality_dominant VARCHAR(30),
    total_alerts    INT,
    mode_used_most  CHAR(1),
    notes           TEXT
);
