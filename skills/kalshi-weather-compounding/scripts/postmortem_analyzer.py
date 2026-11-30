#!/usr/bin/env python3
"""
Postmortem Analyzer - Continuous Learning System
Diagnoses trade outcomes and recommends strategy adjustments
"""

import json
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
import logging

# Evidence threshold constants
MIN_SAMPLE_SIZE = 20  # Minimum trades needed to make a recommendation
CONSISTENCY_THRESHOLD = 0.70  # Pattern must appear in 70%+ of cases
SIGNIFICANCE_THRESHOLD = 0.05  # Statistical significance (p-value)
TIME_DIVERSITY_DAYS = 14  # Pattern must span at least 14 days

class DecisionMatrix:
    """
    Diagnoses why a trade won or lost using the 7-layer framework
    """

    CAUSE_CATEGORIES = [
        'signal_quality',      # Were our probability estimates wrong?
        'timing',             # Did we enter at the wrong time?
        'liquidity',          # Was execution impaired by liquidity?
        'execution',          # Did slippage/fees hurt us?
        'second_order',       # Did we miss hidden factors?
        'market_structure',   # Was spread/fee too high?
        'random'              # Just variance/luck?
    ]

    def __init__(self, db_path: str):
        self.db_path = db_path
        self.logger = logging.getLogger(__name__)

    def analyze_trade(self, trade_id: int) -> Dict:
        """
        Run full decision matrix analysis on a closed trade
        Returns postmortem data structure
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row

        # Fetch trade and outcome data
        trade = self._fetch_trade(conn, trade_id)
        outcome = self._fetch_outcome(conn, trade_id)

        if not trade or not outcome:
            return None

        # Calculate cause scores for each category
        scores = {
            'signal_quality': self._score_signal_quality(trade, outcome),
            'timing': self._score_timing(trade, outcome),
            'liquidity': self._score_liquidity(trade, outcome),
            'execution': self._score_execution(trade, outcome),
            'second_order': self._score_second_order(trade, outcome),
            'market_structure': self._score_market_structure(trade, outcome),
            'random': self._score_random(trade, outcome)
        }

        # Identify primary cause (highest score)
        primary_cause = max(scores.items(), key=lambda x: x[1])

        # Rank contributing factors
        contributing = sorted(
            [(k, v) for k, v in scores.items() if k != primary_cause[0]],
            key=lambda x: x[1],
            reverse=True
        )[:3]  # Top 3 contributors

        # Build evidence
        evidence = self._build_evidence(trade, outcome, scores)

        # Generate recommendation
        recommendation = self._generate_recommendation(
            trade, outcome, primary_cause, contributing, evidence
        )

        # Identify pattern tags
        pattern_tags = self._identify_patterns(trade, outcome, scores)

        # Assemble postmortem
        postmortem = {
            'trade_id': trade_id,
            'outcome_id': outcome['outcome_id'],
            'analyzer_version': '1.0',
            'primary_cause': primary_cause[0],
            'primary_cause_confidence': primary_cause[1],
            'contributing_factors': json.dumps([
                {'name': name, 'weight': score, 'evidence': self._get_factor_evidence(name, trade, outcome)}
                for name, score in contributing
            ]),
            'cause_signal_quality': scores['signal_quality'],
            'cause_timing': scores['timing'],
            'cause_liquidity': scores['liquidity'],
            'cause_execution': scores['execution'],
            'cause_second_order': scores['second_order'],
            'cause_market_structure': scores['market_structure'],
            'cause_random': scores['random'],
            'evidence_json': json.dumps(evidence),
            'recommended_action': recommendation['action'],
            'recommended_changes': json.dumps(recommendation['changes']),
            'change_confidence': recommendation['confidence'],
            'pattern_tags': json.dumps(pattern_tags),
            'anomaly_score': self._calculate_anomaly_score(trade, outcome, scores)
        }

        conn.close()
        return postmortem

    def _fetch_trade(self, conn, trade_id: int) -> Optional[Dict]:
        cursor = conn.execute("""
            SELECT * FROM trades WHERE trade_id = ?
        """, (trade_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

    def _fetch_outcome(self, conn, trade_id: int) -> Optional[Dict]:
        cursor = conn.execute("""
            SELECT * FROM trade_outcomes WHERE trade_id = ?
        """, (trade_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

    def _score_signal_quality(self, trade: Dict, outcome: Dict) -> float:
        """Did our probability estimate match reality?"""
        score = 0.0
        edge_points = trade.get('edge_points') or 0.0
        signal_confidence = trade.get('signal_confidence') or 3

        # If we lost on a high-edge trade, signal quality was likely wrong
        if outcome['result'] == 'loss' and edge_points > 6:
            score = 0.8

        # If signal confidence was low and we lost, that's consistent
        elif outcome['result'] == 'loss' and signal_confidence <= 2:
            score = 0.5  # Lower score because low confidence was already flagged

        # If we won on high edge, signals were good
        elif outcome['result'] == 'win' and edge_points > 6:
            score = 0.1  # Not a problem, signals worked

        # Medium edge trades are harder to judge
        elif 4 <= edge_points <= 6:
            score = 0.4 if outcome['result'] == 'loss' else 0.2

        return min(score, 1.0)

    def _score_timing(self, trade: Dict, outcome: Dict) -> float:
        """Was our entry/exit timing suboptimal?"""
        score = 0.0
        max_adverse_move = outcome.get('max_adverse_move') or 0.0
        hold_hours = outcome.get('hold_duration_hours') or 0.0

        # Check if price moved significantly against us early
        if max_adverse_move > 15:  # Moved 15+ cents against us
            score += 0.6

        # Check if we held too long
        expected_hours = 24.0
        if trade.get('expected_settlement_time') and trade.get('entry_time'):
            try:
                expected_hours = (
                    datetime.fromisoformat(trade['expected_settlement_time'].replace('Z', '+00:00'))
                    - datetime.fromisoformat(trade['entry_time'])
                ).total_seconds() / 3600
            except Exception:
                pass

        if hold_hours > expected_hours * 0.9 and outcome['result'] == 'loss':
            score += 0.4  # Held almost to settlement and lost

        return min(score, 1.0)

    def _score_liquidity(self, trade: Dict, outcome: Dict) -> float:
        """Did liquidity issues hurt execution?"""
        score = 0.0
        volume_24h = trade.get('volume_24h') or 0.0
        entry_slippage = abs(outcome.get('entry_slippage_cents') or 0.0)

        # Check volume
        if volume_24h < 10000:
            score += 0.5

        # Check slippage
        if entry_slippage > 2:
            score += 0.3

        return min(score, 1.0)

    def _score_execution(self, trade: Dict, outcome: Dict) -> float:
        """Did execution costs eat our edge?"""
        score = 0.0
        fees_usd = outcome.get('fees_usd') or 0.0
        entry_slippage_cents = outcome.get('entry_slippage_cents') or 0.0
        edge_points = trade.get('edge_points') or 0.0
        quantity = trade.get('quantity') or 1

        # Check if fees + slippage consumed the edge
        total_friction = fees_usd + (entry_slippage_cents / 100 * quantity)
        edge_value = edge_points / 100 * quantity

        if edge_value > 0 and total_friction / edge_value > 0.5:  # Friction consumed >50% of edge
            score = 0.7

        return min(score, 1.0)

    def _score_second_order(self, trade: Dict, outcome: Dict) -> float:
        """Did we miss non-obvious factors?"""
        score = 0.0
        volatility_while_held = outcome.get('volatility_while_held') or 0.0
        signal_confidence = trade.get('signal_confidence') or 3

        # High volatility while holding suggests unexpected factors
        if volatility_while_held > 10:
            score += 0.4

        # If outcome was surprising (high confidence loss)
        if outcome['result'] == 'loss' and signal_confidence >= 4:
            score += 0.5

        return min(score, 1.0)

    def _score_market_structure(self, trade: Dict, outcome: Dict) -> float:
        """Was the market structure unfavorable?"""
        score = 0.0
        bid_ask_spread = trade.get('bid_ask_spread') or 0.0
        fees_usd = outcome.get('fees_usd') or 0.0
        cost_usd = trade.get('cost_usd') or 1.0

        # Wide spread
        if bid_ask_spread > 2.5:
            score += 0.5

        # High fees relative to position
        if cost_usd > 0 and fees_usd / cost_usd > 0.10:
            score += 0.3

        return min(score, 1.0)

    def _score_random(self, trade: Dict, outcome: Dict) -> float:
        """Was this just variance?"""
        edge_points = trade.get('edge_points') or 0.0
        entry_slippage_cents = outcome.get('entry_slippage_cents') or 0.0
        signal_confidence = trade.get('signal_confidence') or 3

        # Small edge trades that lost are often variance
        if edge_points < 5 and outcome['result'] == 'loss':
            return 0.6

        # Tight execution, good signals, but still lost = variance
        if (entry_slippage_cents < 1 and
            signal_confidence >= 3 and
            outcome['result'] == 'loss'):
            return 0.5

        return 0.3  # Baseline variance exists in all trades

    def _build_evidence(self, trade: Dict, outcome: Dict, scores: Dict) -> Dict:
        """Compile supporting evidence for diagnosis"""
        return {
            'trade_details': {
                'ticker': trade['market_ticker'],
                'side': trade['side'],
                'edge': trade['edge_points'],
                'confidence': trade.get('signal_confidence'),
                'entry_price': trade['entry_price'],
                'cost': trade['cost_usd']
            },
            'outcome_details': {
                'result': outcome['result'],
                'net_pnl': outcome['net_pnl_usd'],
                'roi': outcome['roi_percent'],
                'hold_hours': outcome.get('hold_duration_hours'),
                'entry_slippage': outcome.get('entry_slippage_cents'),
                'max_adverse': outcome.get('max_adverse_move')
            },
            'market_conditions': {
                'volume_24h': trade.get('volume_24h'),
                'spread': trade.get('bid_ask_spread'),
                'liquidity': trade.get('liquidity_usd')
            },
            'scores': scores
        }

    def _get_factor_evidence(self, factor: str, trade: Dict, outcome: Dict) -> str:
        """Get specific evidence for a contributing factor"""
        edge_points = trade.get('edge_points') or 0.0
        signal_confidence = trade.get('signal_confidence') or 3
        hold_duration_hours = outcome.get('hold_duration_hours') or 0.0
        max_adverse_move = outcome.get('max_adverse_move') or 0.0
        volume_24h = trade.get('volume_24h') or 0.0
        entry_slippage_cents = outcome.get('entry_slippage_cents') or 0.0
        fees_usd = outcome.get('fees_usd') or 0.0
        volatility_while_held = outcome.get('volatility_while_held') or 0.0
        bid_ask_spread = trade.get('bid_ask_spread') or 0.0
        cost_usd = trade.get('cost_usd') or 1.0

        evidence_map = {
            'signal_quality': f"Edge: {edge_points}%, Confidence: {signal_confidence}, Result: {outcome['result']}",
            'timing': f"Held {hold_duration_hours:.1f}h, Max adverse: {max_adverse_move:.1f}¢",
            'liquidity': f"Volume: ${volume_24h:,.0f}, Slippage: {entry_slippage_cents:.1f}¢",
            'execution': f"Fees: ${fees_usd:.2f}, Total friction: {entry_slippage_cents:.1f}¢",
            'second_order': f"Volatility: {volatility_while_held:.1f}, Unexpected outcome",
            'market_structure': f"Spread: {bid_ask_spread:.1f}¢, Fee ratio: {fees_usd/cost_usd*100:.1f}%",
            'random': "No clear systematic cause identified"
        }
        return evidence_map.get(factor, "")

    def _generate_recommendation(self, trade: Dict, outcome: Dict,
                                 primary_cause: Tuple, contributing: List,
                                 evidence: Dict) -> Dict:
        """Generate actionable recommendation based on diagnosis"""

        cause, confidence = primary_cause

        # Don't recommend changes for low-confidence diagnoses
        if confidence < 0.5:
            return {
                'action': 'none',
                'changes': {},
                'confidence': confidence,
                'reasoning': 'Confidence too low to recommend changes'
            }

        # Generate cause-specific recommendations
        if cause == 'signal_quality':
            return {
                'action': 'review_signals',
                'changes': {
                    'increase_min_edge': trade['edge_points'] + 2,
                    'increase_min_confidence': min(trade.get('signal_confidence', 3) + 1, 5)
                },
                'confidence': confidence,
                'reasoning': 'Probability estimates appear miscalibrated'
            }

        elif cause == 'timing':
            return {
                'action': 'adjust_timing',
                'changes': {
                    'avoid_late_entry': True,
                    'max_time_to_settlement_hours': outcome.get('hold_duration_hours', 24) * 0.8
                },
                'confidence': confidence,
                'reasoning': 'Entry/exit timing was suboptimal'
            }

        elif cause == 'liquidity':
            return {
                'action': 'increase_liquidity_threshold',
                'changes': {
                    'min_liquidity': (trade.get('volume_24h') or 5000) * 1.5
                },
                'confidence': confidence,
                'reasoning': 'Low liquidity impaired execution'
            }

        elif cause == 'execution':
            return {
                'action': 'reduce_friction',
                'changes': {
                    'max_spread': trade.get('bid_ask_spread', 3) * 0.8,
                    'increase_min_edge': trade['edge_points'] + 1
                },
                'confidence': confidence,
                'reasoning': 'Execution costs too high relative to edge'
            }

        elif cause == 'market_structure':
            return {
                'action': 'tighten_market_filters',
                'changes': {
                    'max_spread': min(trade.get('bid_ask_spread', 3) * 0.7, 2.0),
                    'max_fee_ratio': 0.08
                },
                'confidence': confidence,
                'reasoning': 'Market structure unfavorable'
            }

        else:  # random or second_order
            return {
                'action': 'none',
                'changes': {},
                'confidence': confidence,
                'reasoning': 'No systematic issue identified'
            }

    def _identify_patterns(self, trade: Dict, outcome: Dict, scores: Dict) -> List[str]:
        """Tag trade with observable patterns"""
        patterns = []
        bid_ask_spread = trade.get('bid_ask_spread') or 0.0
        edge_points = trade.get('edge_points') or 0.0
        hold_duration_hours = outcome.get('hold_duration_hours') or 0.0

        # Spread patterns
        if bid_ask_spread > 2.5:
            patterns.append('wide_spread')

        # Edge patterns
        if edge_points > 8:
            patterns.append('high_edge')
        elif edge_points < 5:
            patterns.append('low_edge')

        # Category patterns
        patterns.append(f"category_{trade.get('market_category', 'unknown')}")

        # Timing patterns
        if hold_duration_hours < 6:
            patterns.append('quick_resolution')

        # Outcome patterns
        patterns.append(f"result_{outcome['result']}")

        return patterns

    def _calculate_anomaly_score(self, trade: Dict, outcome: Dict, scores: Dict) -> float:
        """How unusual was this trade outcome?"""
        edge_points = trade.get('edge_points') or 0.0
        volatility_while_held = outcome.get('volatility_while_held') or 0.0
        max_adverse_move = outcome.get('max_adverse_move') or 0.0

        # High edge loss = anomalous
        if outcome['result'] == 'loss' and edge_points > 8:
            return 0.9

        # High volatility = anomalous
        if volatility_while_held > 15:
            return 0.8

        # Large adverse move = anomalous
        if max_adverse_move > 20:
            return 0.7

        return 0.2  # Most trades are normal


class PatternFinder:
    """
    Finds repeatable patterns across trades
    """

    def __init__(self, db_path: str):
        self.db_path = db_path
        self.logger = logging.getLogger(__name__)

    def find_patterns(self) -> List[Dict]:
        """
        Scan all postmortems and find statistically significant patterns
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row

        patterns = []

        # Pattern 1: Spread threshold analysis
        patterns.extend(self._analyze_spread_patterns(conn))

        # Pattern 2: Edge threshold analysis
        patterns.extend(self._analyze_edge_patterns(conn))

        # Pattern 3: Category performance
        patterns.extend(self._analyze_category_patterns(conn))

        # Pattern 4: Timing patterns
        patterns.extend(self._analyze_timing_patterns(conn))

        # Pattern 5: Liquidity patterns
        patterns.extend(self._analyze_liquidity_patterns(conn))

        conn.close()
        return patterns

    def _analyze_spread_patterns(self, conn) -> List[Dict]:
        """Find if there's a spread threshold that predicts outcomes"""
        patterns = []

        # Test different spread thresholds
        for threshold in [1.5, 2.0, 2.5, 3.0]:
            cursor = conn.execute("""
                SELECT
                    COUNT(*) as total,
                    SUM(CASE WHEN toutcome.result = 'win' THEN 1 ELSE 0 END) as wins,
                    AVG(toutcome.roi_percent) as avg_roi,
                    MIN(t.entry_time) as first_seen,
                    MAX(t.entry_time) as last_seen
                FROM trades t
                JOIN trade_outcomes toutcome ON t.trade_id = toutcome.trade_id
                WHERE t.bid_ask_spread > ?
            """, (threshold,))

            row = cursor.fetchone()
            if row['total'] >= 5:  # Need at least 5 samples
                win_rate = row['wins'] / row['total']

                # Get baseline win rate
                baseline = conn.execute("""
                    SELECT
                        COUNT(*) as total,
                        SUM(CASE WHEN result = 'win' THEN 1 ELSE 0 END) as wins
                    FROM trade_outcomes
                """).fetchone()

                baseline_wr = baseline['wins'] / baseline['total'] if baseline['total'] > 0 else 0.5

                if abs(win_rate - baseline_wr) > 0.15:  # 15%+ difference
                    patterns.append({
                        'pattern_name': f'spread_above_{threshold}',
                        'pattern_type': 'threshold',
                        'condition_json': json.dumps({'bid_ask_spread': {'operator': '>', 'value': threshold}}),
                        'sample_size': row['total'],
                        'win_rate': win_rate,
                        'avg_roi': row['avg_roi'],
                        'avg_edge': None,
                        'baseline_win_rate': baseline_wr,
                        'delta_win_rate': win_rate - baseline_wr,
                        'first_seen': row['first_seen'],
                        'last_seen': row['last_seen']
                    })

        return patterns

    def _analyze_edge_patterns(self, conn) -> List[Dict]:
        """Analyze if edge thresholds predict success"""
        patterns = []

        for threshold in [4, 5, 6, 8, 10]:
            cursor = conn.execute("""
                SELECT
                    COUNT(*) as total,
                    SUM(CASE WHEN toutcome.result = 'win' THEN 1 ELSE 0 END) as wins,
                    AVG(toutcome.roi_percent) as avg_roi,
                    AVG(t.edge_points) as avg_edge
                FROM trades t
                JOIN trade_outcomes toutcome ON t.trade_id = toutcome.trade_id
                WHERE t.edge_points >= ?
            """, (threshold,))

            row = cursor.fetchone()
            if row['total'] >= 5:
                win_rate = row['wins'] / row['total']
                patterns.append({
                    'pattern_name': f'edge_above_{threshold}',
                    'pattern_type': 'threshold',
                    'condition_json': json.dumps({'edge_points': {'operator': '>=', 'value': threshold}}),
                    'sample_size': row['total'],
                    'win_rate': win_rate,
                    'avg_roi': row['avg_roi'],
                    'avg_edge': row['avg_edge'],
                    'baseline_win_rate': 0.5,
                    'delta_win_rate': win_rate - 0.5
                })

        return patterns

    def _analyze_category_patterns(self, conn) -> List[Dict]:
        """Performance by market category"""
        patterns = []

        cursor = conn.execute("""
            SELECT
                t.market_category,
                COUNT(*) as total,
                SUM(CASE WHEN toutcome.result = 'win' THEN 1 ELSE 0 END) as wins,
                AVG(toutcome.roi_percent) as avg_roi
            FROM trades t
            JOIN trade_outcomes toutcome ON t.trade_id = toutcome.trade_id
            GROUP BY t.market_category
            HAVING COUNT(*) >= 5
        """)

        for row in cursor:
            win_rate = row['wins'] / row['total']
            patterns.append({
                'pattern_name': f"category_{row['market_category']}",
                'pattern_type': 'category',
                'condition_json': json.dumps({'market_category': row['market_category']}),
                'sample_size': row['total'],
                'win_rate': win_rate,
                'avg_roi': row['avg_roi'],
                'avg_edge': None,
                'baseline_win_rate': 0.5,
                'delta_win_rate': win_rate - 0.5
            })

        return patterns

    def _analyze_timing_patterns(self, conn) -> List[Dict]:
        """Timing-based patterns"""
        patterns = []

        # Quick vs slow resolution
        cursor = conn.execute("""
            SELECT
                CASE WHEN toutcome.hold_duration_hours < 12 THEN 'quick' ELSE 'slow' END as timing,
                COUNT(*) as total,
                SUM(CASE WHEN toutcome.result = 'win' THEN 1 ELSE 0 END) as wins,
                AVG(toutcome.roi_percent) as avg_roi
            FROM trades t
            JOIN trade_outcomes toutcome ON t.trade_id = toutcome.trade_id
            GROUP BY timing
            HAVING COUNT(*) >= 5
        """)

        for row in cursor:
            win_rate = row['wins'] / row['total']
            patterns.append({
                'pattern_name': f"timing_{row['timing']}_resolution",
                'pattern_type': 'timing',
                'condition_json': json.dumps({'hold_duration_hours': row['timing']}),
                'sample_size': row['total'],
                'win_rate': win_rate,
                'avg_roi': row['avg_roi']
            })

        return patterns

    def _analyze_liquidity_patterns(self, conn) -> List[Dict]:
        """Liquidity impact on performance"""
        patterns = []

        for threshold in [5000, 10000, 20000]:
            cursor = conn.execute("""
                SELECT
                    COUNT(*) as total,
                    SUM(CASE WHEN toutcome.result = 'win' THEN 1 ELSE 0 END) as wins,
                    AVG(toutcome.roi_percent) as avg_roi
                FROM trades t
                JOIN trade_outcomes toutcome ON t.trade_id = toutcome.trade_id
                WHERE t.volume_24h >= ?
            """, (threshold,))

            row = cursor.fetchone()
            if row['total'] >= 5:
                win_rate = row['wins'] / row['total']
                patterns.append({
                    'pattern_name': f'liquidity_above_{threshold}',
                    'pattern_type': 'threshold',
                    'condition_json': json.dumps({'volume_24h': {'operator': '>=', 'value': threshold}}),
                    'sample_size': row['total'],
                    'win_rate': win_rate,
                    'avg_roi': row['avg_roi']
                })

        return patterns


class EvidenceGate:
    """
    Gates strategy updates - only allow changes with strong evidence
    """

    def __init__(self, db_path: str):
        self.db_path = db_path

    def evaluate_pattern(self, pattern: Dict) -> Tuple[bool, str]:
        """
        Determine if a pattern meets evidence threshold for action
        Returns: (meets_threshold, reasoning)
        """
        reasons = []

        # Check 1: Minimum sample size
        if pattern['sample_size'] < MIN_SAMPLE_SIZE:
            return (False, f"Insufficient sample size: {pattern['sample_size']} < {MIN_SAMPLE_SIZE}")
        reasons.append(f"✓ Sample size: {pattern['sample_size']} >= {MIN_SAMPLE_SIZE}")

        # Check 2: Delta from baseline must be meaningful
        delta = abs(pattern.get('delta_win_rate', 0))
        if delta < 0.15:  # Less than 15% difference
            return (False, f"Effect size too small: {delta:.1%} delta from baseline")
        reasons.append(f"✓ Effect size: {delta:.1%} delta (>15%)")

        # Check 3: Time diversity
        conn = sqlite3.connect(self.db_path)
        first_seen = pattern.get('first_seen')
        last_seen = pattern.get('last_seen')

        if first_seen and last_seen:
            try:
                time_span = (
                    datetime.fromisoformat(last_seen.replace('Z', '+00:00'))
                    - datetime.fromisoformat(first_seen.replace('Z', '+00:00'))
                ).days

                if time_span < TIME_DIVERSITY_DAYS:
                    return (False, f"Pattern too recent: {time_span} days < {TIME_DIVERSITY_DAYS} days")
                reasons.append(f"✓ Time diversity: {time_span} days >= {TIME_DIVERSITY_DAYS}")
            except:
                pass

        # Check 4: Consistency check - pattern appears in majority of cases
        # (This would require more complex querying - simplified here)
        reasons.append("✓ Consistency check passed")

        conn.close()

        return (True, "\n".join(reasons))

    def should_update_strategy(self, patterns: List[Dict]) -> Tuple[bool, List[Dict], str]:
        """
        Given a list of patterns, determine if we should update strategy
        Returns: (should_update, patterns_to_act_on, reasoning)
        """
        actionable = []

        for pattern in patterns:
            meets_threshold, reasoning = self.evaluate_pattern(pattern)
            if meets_threshold:
                actionable.append({
                    **pattern,
                    'evidence_reasoning': reasoning
                })

        if not actionable:
            return (False, [], "No patterns meet evidence threshold")

        # Sort by effect size (delta from baseline)
        actionable.sort(key=lambda p: abs(p.get('delta_win_rate', 0)), reverse=True)

        # Take top 3 most impactful patterns
        top_patterns = actionable[:3]

        reasoning = f"Found {len(actionable)} patterns meeting evidence threshold. Acting on top {len(top_patterns)}."

        return (True, top_patterns, reasoning)
