-- Kalshi Continuous Learning Database Schema
-- SQLite database for tracking trades, outcomes, and learning

-- Settings versions (immutable snapshots)
CREATE TABLE IF NOT EXISTS settings_versions (
    version_id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    config_json TEXT NOT NULL, -- Full config snapshot
    reason TEXT, -- Why this version was created
    evidence_summary TEXT -- What evidence led to this change
);

-- Trade entries (when we open a position)
CREATE TABLE IF NOT EXISTS trades (
    trade_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    settings_version_id INTEGER NOT NULL,

    -- Market identification
    market_ticker TEXT NOT NULL,
    market_title TEXT,
    market_category TEXT,
    series_ticker TEXT,

    -- Entry details
    entry_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    side TEXT NOT NULL, -- 'yes' or 'no'
    entry_price REAL NOT NULL, -- Price paid (0-100 cents)
    quantity REAL NOT NULL, -- Exact exchange fill, including fractional contracts
    requested_quantity REAL, -- Size submitted before partial-fill reconciliation
    order_id TEXT, -- Kalshi order ID used for exchange reconciliation
    order_ids_json TEXT, -- Every staged IOC order used for this position
    target_cost_usd REAL, -- 60% compounding budget for this execution
    fees_usd REAL DEFAULT 0,
    cost_usd REAL NOT NULL, -- Total cost paid

    -- Edge calculation at entry
    our_probability REAL, -- Our estimated probability (0-1)
    market_probability REAL, -- Market implied probability (0-1)
    edge_points REAL, -- Difference in probability points

    -- Market conditions at entry
    bid_ask_spread REAL, -- Spread at entry (cents)
    volume_24h REAL, -- 24h volume at entry
    liquidity_usd REAL, -- Available liquidity

    -- Signal quality
    signal_confidence INTEGER, -- 1-5 scale
    signal_sources TEXT, -- JSON list of data sources used

    -- Settlement
    expected_settlement_time TIMESTAMP,
    settlement_source TEXT,

    -- Status
    status TEXT DEFAULT 'open', -- open, closed, settled

    FOREIGN KEY (settings_version_id) REFERENCES settings_versions(version_id)
);

-- Trade outcomes (when position closes/settles)
CREATE TABLE IF NOT EXISTS trade_outcomes (
    outcome_id INTEGER PRIMARY KEY AUTOINCREMENT,
    trade_id INTEGER NOT NULL UNIQUE,

    -- Exit details
    exit_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    exit_price REAL, -- Price at exit (if sold early) or settlement value
    exit_reason TEXT, -- 'settled', 'early_exit', 'stop_loss'

    -- P&L
    gross_pnl_usd REAL NOT NULL, -- Before fees
    fees_usd REAL NOT NULL,
    net_pnl_usd REAL NOT NULL, -- After fees
    roi_percent REAL, -- Return on investment

    -- Timing
    hold_duration_hours REAL,

    -- Execution quality
    entry_slippage_cents REAL, -- How much worse than expected entry
    exit_slippage_cents REAL,

    -- Market behavior while holding
    max_favorable_move REAL, -- Best price seen while holding
    max_adverse_move REAL, -- Worst price seen while holding
    volatility_while_held REAL, -- Price volatility during hold

    -- Settlement
    actual_outcome TEXT, -- What actually happened
    settlement_value INTEGER, -- 0 or 100

    -- Result
    result TEXT NOT NULL, -- 'win', 'loss', 'breakeven'

    FOREIGN KEY (trade_id) REFERENCES trades(trade_id)
);

-- Postmortems (structured analysis of each trade)
CREATE TABLE IF NOT EXISTS postmortems (
    postmortem_id INTEGER PRIMARY KEY AUTOINCREMENT,
    trade_id INTEGER NOT NULL UNIQUE,
    outcome_id INTEGER NOT NULL,

    -- Analysis metadata
    analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    analyzer_version TEXT, -- Version of postmortem logic

    -- Decision matrix output
    primary_cause TEXT NOT NULL, -- Single most important factor
    primary_cause_confidence REAL, -- 0-1 confidence

    contributing_factors TEXT NOT NULL, -- JSON array of ranked factors
    -- Each factor: {name, weight, evidence}

    -- Diagnosis categories (one will be primary_cause)
    cause_signal_quality REAL, -- 0-1 score: were our signals wrong?
    cause_timing REAL, -- 0-1: was timing off?
    cause_liquidity REAL, -- 0-1: liquidity issues?
    cause_execution REAL, -- 0-1: execution problems?
    cause_second_order REAL, -- 0-1: missed second-order effects?
    cause_market_structure REAL, -- 0-1: spread/fees too high?
    cause_random REAL, -- 0-1: just variance?

    -- Supporting evidence
    evidence_json TEXT NOT NULL, -- Detailed evidence for diagnosis

    -- Recommendations
    recommended_action TEXT, -- 'none', 'adjust_parameter', 'avoid_pattern', etc.
    recommended_changes TEXT, -- JSON with specific changes
    change_confidence REAL, -- How confident in the recommendation

    -- Learning classification
    pattern_tags TEXT, -- JSON array of patterns this trade exhibits
    anomaly_score REAL, -- How unusual was this trade? (0-1)

    FOREIGN KEY (trade_id) REFERENCES trades(trade_id),
    FOREIGN KEY (outcome_id) REFERENCES trade_outcomes(outcome_id)
);

-- Pattern insights (aggregated learnings)
CREATE TABLE IF NOT EXISTS pattern_insights (
    insight_id INTEGER PRIMARY KEY AUTOINCREMENT,
    discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- Pattern identification
    pattern_name TEXT NOT NULL,
    pattern_type TEXT NOT NULL, -- 'correlation', 'threshold', 'timing', 'category'

    -- Pattern definition
    condition_json TEXT NOT NULL, -- What defines this pattern

    -- Statistics
    sample_size INTEGER NOT NULL, -- How many trades match this pattern
    win_rate REAL, -- Win rate for trades matching this pattern
    avg_roi REAL, -- Average ROI
    avg_edge REAL, -- Average edge

    -- Comparison to baseline
    baseline_win_rate REAL, -- Overall win rate
    delta_win_rate REAL, -- Difference from baseline
    statistical_significance REAL, -- p-value or confidence

    -- Time distribution
    first_seen TIMESTAMP,
    last_seen TIMESTAMP,
    occurrence_frequency TEXT, -- 'consistent', 'sporadic', 'recent_only'

    -- Status
    status TEXT DEFAULT 'observed', -- observed, validated, actionable, implemented

    -- Evidence strength
    evidence_score REAL, -- 0-1: how strong is the evidence?
    meets_threshold BOOLEAN DEFAULT 0 -- Does it meet evidence threshold?
);

-- Strategy updates (version control for strategy changes)
CREATE TABLE IF NOT EXISTS strategy_updates (
    update_id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- Versioning
    from_version_id INTEGER NOT NULL,
    to_version_id INTEGER NOT NULL,

    -- Change details
    change_type TEXT NOT NULL, -- 'parameter_adjustment', 'rule_addition', 'threshold_change'
    change_summary TEXT NOT NULL,
    change_details_json TEXT NOT NULL, -- Specific parameter changes

    -- Evidence basis
    insight_id INTEGER, -- Which pattern insight triggered this
    supporting_trades TEXT, -- JSON array of trade_ids supporting this change
    sample_size INTEGER,
    evidence_score REAL,

    -- Reasoning
    reasoning TEXT NOT NULL, -- Why this change was made
    expected_impact TEXT, -- What we expect to happen

    -- Gating
    met_minimum_sample BOOLEAN,
    met_consistency_threshold BOOLEAN,
    met_significance_threshold BOOLEAN,

    -- Validation
    validation_period_days INTEGER DEFAULT 30,
    validation_status TEXT DEFAULT 'active', -- active, validated, reverted

    FOREIGN KEY (from_version_id) REFERENCES settings_versions(version_id),
    FOREIGN KEY (to_version_id) REFERENCES settings_versions(version_id),
    FOREIGN KEY (insight_id) REFERENCES pattern_insights(insight_id)
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_trades_status ON trades(status);
CREATE INDEX IF NOT EXISTS idx_trades_entry_time ON trades(entry_time);
CREATE INDEX IF NOT EXISTS idx_outcomes_result ON trade_outcomes(result);
CREATE INDEX IF NOT EXISTS idx_patterns_status ON pattern_insights(status);
CREATE INDEX IF NOT EXISTS idx_patterns_evidence ON pattern_insights(meets_threshold);

-- Initial settings version: v17 decided-only strategy (see STRATEGY.md)
INSERT OR IGNORE INTO settings_versions (version_id, config_json, reason)
VALUES (1, '{"daily_max_spend_usd": 5000, "daily_max_loss_usd": 5000, "risk_level": "aggressive", "min_expected_edge": 4, "min_liquidity": 5000, "max_spread": 0.03, "force_daily_trade": false, "learning_enabled": true, "entry_price_min_cents": 70, "entry_price_max_cents": 97, "event_mode_size_multiplier": 1.25, "max_concurrent_positions": 3, "trading_mode": "safe", "entry_price_min_cents_aggressive": 30, "aggressive_target_usd": 100.0, "aggressive_stop_usd": 25.0, "forecast_error_sd_f": 2.5, "same_day_snipe_only": false, "ensemble_enabled": true, "ensemble_max_spread_f": 4.0, "strategy": "v17_decided_only"}', 'v17 decided-only: live trades only on arithmetically decided outcomes under the price ceiling; forecast trades benched to the paper book');
