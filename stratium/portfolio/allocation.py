"""Portfolio allocation comparison: Equal Weight, Risk Parity, E4 optimizer, and E5 isolation (STR-017)."""

from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.errors import InvalidConfigError

DEFAULT_ALLOCATION_DIR = Path("data/allocation")
ALLOCATION_TOL = 1e-6
RIDGE_EPS = 1e-6

SolverStatus = Literal[
    "OPTIMAL",
    "REGULARIZED_FALLBACK",
    "INSUFFICIENT_HISTORY_FALLBACK",
    "INFEASIBLE_FALLBACK",
]

AllocationMethod = Literal[
    "EQUAL_WEIGHT",
    "RISK_PARITY",
    "E4_CONSTRAINED",
]

TradeDiffStatus = Literal["UNCHANGED", "RESIZED", "BLOCKED", "PROTECTIVE_EXIT"]


class AllocationCandidateInput(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    symbol: str
    sector: str
    price_inr: float = Field(gt=0.0)
    current_shares: int = Field(default=0, ge=0)
    # Gross expected return over `horizon_sessions` (before incremental turnover cost).
    expected_return_gross: float
    # Predictive uncertainty (standard deviation over `horizon_sessions`).
    uncertainty: float = Field(ge=0.0)
    # Volatility-scaled stop distance in INR per share (used by E5 sizing).
    stop_distance_inr: float = Field(gt=0.0)
    # Historical simple daily returns ending on or before as_of_date (causal).
    daily_returns: tuple[float, ...] = ()
    # Realized forward return over the replay window (used ONLY for missed-gain reporting).
    realized_window_return: float = 0.0
    # Whether a mandatory protective exit applies to an existing holding.
    mandatory_exit: bool = False


class AllocationPolicyConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    equity_inr: float = Field(default=1_000_000.0, gt=0.0)
    horizon_sessions: int = Field(default=10, ge=1)
    min_history_sessions: int = Field(default=20, ge=2)
    stock_cap_pct: float = Field(default=0.15, gt=0.0, le=1.0)
    sector_cap_pct: float = Field(default=0.30, gt=0.0, le=1.0)
    max_invested_pct: float = Field(default=0.90, ge=0.0, le=1.0)
    min_invested_pct: float = Field(default=0.0, ge=0.0, le=1.0)
    risk_aversion: float = Field(default=2.0, ge=0.0)
    uncertainty_penalty: float = Field(default=0.5, ge=0.0)
    one_way_cost_bps: float = Field(default=10.0, ge=0.0)
    # Whether expected_return_gross already includes transaction costs.
    # Always False by default so turnover cost is charged exactly once.
    returns_are_net_of_cost: bool = False
    # Optional explicit feasibility check override for deterministic failure fixtures.
    force_infeasible: bool = False
    # E5 risk controls
    e4_baseline_risk_budget_pct: float = Field(default=0.005, gt=0.0, le=0.05)
    e5_daily_loss_gate_pct: float = Field(default=0.02, gt=0.0)
    e5_current_daily_loss_pct: float = Field(default=0.0, ge=0.0)
    e5_drawdown_throttle_pct: float = Field(default=0.06, gt=0.0)
    e5_current_drawdown_pct: float = Field(default=0.0, ge=0.0)
    e5_throttle_multiplier: float = Field(default=0.5, gt=0.0, le=1.0)
    e5_blocked_sectors: tuple[str, ...] = ()
    # Deterministic covariance regularization.
    ridge_eps: float = Field(default=RIDGE_EPS, gt=0.0)


class AssetAllocationRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    symbol: str
    sector: str
    price_inr: float
    current_weight: float
    proposed_weight: float
    achieved_weight: float
    proposed_shares: int = Field(ge=0)
    achieved_shares: int = Field(ge=0)
    notional_inr: float = Field(ge=0.0)
    turnover_weight: float = Field(ge=0.0)
    turnover_cost_inr: float = Field(ge=0.0)
    marginal_variance_contrib: float = Field(ge=0.0)
    variance_contrib_share: float = Field(ge=0.0, le=1.0001)
    expected_return_gross: float
    uncertainty_penalty_term: float
    net_objective_contrib: float
    constraint_notes: tuple[str, ...] = ()


class MethodAllocationResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    method: AllocationMethod
    solver_status: SolverStatus
    status_reason: str
    horizon_sessions: int
    covariance_singular: bool = False
    insufficient_history: bool = False
    portfolio_variance: float = Field(ge=0.0)
    portfolio_vol: float = Field(ge=0.0)
    expected_return_gross: float
    uncertainty_penalty_total: float
    turnover_cost_inr: float = Field(ge=0.0)
    turnover_cost_pct: float = Field(ge=0.0)
    objective_value: float
    double_charge_check_ok: bool = True
    invested_weight_proposed: float
    invested_weight_achieved: float
    cash_weight_achieved: float
    cash_balance_inr: float
    weight_plus_cash_sum: float
    constraints_verified_after_rounding: bool
    constraint_violations: tuple[str, ...] = ()
    assets: tuple[AssetAllocationRow, ...]


class E5TradeDiff(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    symbol: str
    sector: str
    e4_shares: int = Field(ge=0)
    e5_shares: int = Field(ge=0)
    delta_shares: int
    status: TradeDiffStatus
    reason: str
    e4_notional_inr: float
    e5_notional_inr: float
    missed_gain_inr: float
    fee_e4_inr: float
    fee_e5_inr: float


class E5RiskIsolationReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    e4_turnover_inr: float
    e5_turnover_inr: float
    turnover_reduction_inr: float
    e4_fees_inr: float
    e5_fees_inr: float
    blocked_trade_count: int
    resized_trade_count: int
    protective_exit_count: int
    e4_drawdown_pct: float
    e5_drawdown_pct: float
    drawdown_improvement_pct: float
    missed_gains_inr: float
    missed_gains_pct: float
    duplicate_fee_check_ok: bool
    trade_diffs: tuple[E5TradeDiff, ...]


class AllocationComparisonReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    report_id: str
    as_of_date: date
    partition: str = "SYNTHETIC"
    mode: Literal["success", "failure"]
    note: str
    policy: AllocationPolicyConfig
    covariance_matrix: dict[str, dict[str, float]]
    covariance_eigen_min_approx: float
    methods: tuple[MethodAllocationResult, ...]
    e5_isolation: E5RiskIsolationReport


def _validate_policy(policy: AllocationPolicyConfig) -> None:
    if policy.min_invested_pct > policy.max_invested_pct + ALLOCATION_TOL:
        raise InvalidConfigError(
            f"min_invested_pct ({policy.min_invested_pct}) exceeds max_invested_pct ({policy.max_invested_pct})"
        )


def _compute_covariance(
    candidates: list[AllocationCandidateInput],
    horizon_sessions: int,
    min_history: int,
    ridge_eps: float,
) -> tuple[list[list[float]], bool, bool, float]:
    """Compute horizon-scaled sample covariance matrix with deterministic regularization."""
    n = len(candidates)
    if n == 0:
        return [], False, False, 0.0

    lengths = [len(c.daily_returns) for c in candidates]
    insufficient = any(length < min_history for length in lengths)
    common_len = min(lengths)

    if common_len < 2:
        # Insufficient history: deterministic diagonal fallback with zero covariance.
        cov = [[0.0] * n for _ in range(n)]
        for i in range(n):
            cov[i][i] = ridge_eps * horizon_sessions
        return cov, True, True, ridge_eps * horizon_sessions

    means = [sum(c.daily_returns[-common_len:]) / common_len for c in candidates]
    cov = [[0.0] * n for _ in range(n)]
    denom = float(common_len - 1)
    for i in range(n):
        ri = candidates[i].daily_returns[-common_len:]
        for j in range(i, n):
            rj = candidates[j].daily_returns[-common_len:]
            s = sum((ri[k] - means[i]) * (rj[k] - means[j]) for k in range(common_len))
            val = (s / denom) * horizon_sessions
            cov[i][j] = val
            cov[j][i] = val

    # Check singularity / near-singularity via determinant for small n or zero/collinear variance.
    singular = False
    for i in range(n):
        if cov[i][i] <= 1e-12:
            singular = True
            break
    if not singular and n >= 2:
        for i in range(n):
            for j in range(i + 1, n):
                denom_corr = math.sqrt(max(cov[i][i] * cov[j][j], 1e-18))
                corr = cov[i][j] / denom_corr
                if abs(corr) >= 0.9999:
                    singular = True
                    break
            if singular:
                break

    if singular:
        for i in range(n):
            cov[i][i] += ridge_eps * horizon_sessions

    # Estimate min diagonal / variance proxy deterministically for reporting.
    min_var = min(cov[i][i] for i in range(n))
    return cov, singular, insufficient, round(min_var, 10)


def _mat_vec(cov: list[list[float]], w: list[float]) -> list[float]:
    n = len(w)
    return [sum(cov[i][j] * w[j] for j in range(n)) for i in range(n)]


def _variance_and_contribs(cov: list[list[float]], w: list[float]) -> tuple[float, list[float], list[float]]:
    sw = _mat_vec(cov, w)
    contribs = [max(0.0, w[i] * sw[i]) for i in range(len(w))]
    total_var = max(0.0, sum(w[i] * sw[i] for i in range(len(w))))
    shares = [
        (c / total_var) if total_var > 1e-15 else 0.0
        for c in contribs
    ]
    return total_var, contribs, shares


def _project_caps(
    raw_w: list[float],
    candidates: list[AllocationCandidateInput],
    policy: AllocationPolicyConfig,
) -> list[float]:
    """Deterministically enforce nonnegativity, stock cap, sector cap, and max_invested_pct."""
    n = len(raw_w)
    w = [max(0.0, min(val, policy.stock_cap_pct)) for val in raw_w]

    # Sector caps (proportional trim inside any breaching sector).
    sectors: dict[str, list[int]] = {}
    for i, c in enumerate(candidates):
        sectors.setdefault(c.sector, []).append(i)
    for idxs in sectors.values():
        sec_sum = sum(w[i] for i in idxs)
        if sec_sum > policy.sector_cap_pct and sec_sum > 0.0:
            scale = policy.sector_cap_pct / sec_sum
            for i in idxs:
                w[i] *= scale

    # Total invested cap.
    tot = sum(w)
    if tot > policy.max_invested_pct and tot > 0.0:
        scale = policy.max_invested_pct / tot
        w = [val * scale for val in w]

    return w


def _solve_equal_weight(
    candidates: list[AllocationCandidateInput],
    policy: AllocationPolicyConfig,
) -> tuple[list[float], SolverStatus, str]:
    n = len(candidates)
    if n == 0:
        return [], "OPTIMAL", "No eligible candidates; held 100% cash."
    base = policy.max_invested_pct / n
    w = _project_caps([base] * n, candidates, policy)
    return w, "OPTIMAL", "Equal weight across eligible candidates with hard caps and cash reserve."


def _solve_risk_parity(
    candidates: list[AllocationCandidateInput],
    cov: list[list[float]],
    policy: AllocationPolicyConfig,
    *,
    singular: bool,
    insufficient: bool,
) -> tuple[list[float], SolverStatus, str]:
    """Iterative multiplicative risk-parity solver targeting equal w_i (Sigma w)_i."""
    n = len(candidates)
    if n == 0:
        return [], "OPTIMAL", "No eligible candidates; held 100% cash."

    if insufficient:
        w = _project_caps([policy.max_invested_pct / n] * n, candidates, policy)
        return (
            w,
            "INSUFFICIENT_HISTORY_FALLBACK",
            "Insufficient return history for covariance; reverted deterministically to capped equal weights.",
        )

    # Start from inverse-volatility weights (exact closed form for 2 assets and uncorrelated diagonal).
    vols = [math.sqrt(max(cov[i][i], 1e-12)) for i in range(n)]
    inv_vol = [1.0 / v for v in vols]
    s_iv = sum(inv_vol)
    w = [policy.max_invested_pct * (iv / s_iv) for iv in inv_vol]

    # Multiplicative updates equalize risk contributions w_i * (Sigma w)_i.
    if not singular:
        for _ in range(250):
            total_var, contribs, _ = _variance_and_contribs(cov, w)
            if total_var <= 1e-15:
                break
            target = total_var / n
            max_rel_err = 0.0
            new_w: list[float] = []
            for i in range(n):
                rc = max(contribs[i], 1e-15)
                ratio = math.sqrt(target / rc)
                # Damped update for guaranteed smooth convergence.
                ratio = max(0.5, min(1.5, ratio))
                new_w.append(w[i] * ratio)
                max_rel_err = max(max_rel_err, abs(rc - target) / target)
            s_new = sum(new_w)
            if s_new > 0.0:
                w = [policy.max_invested_pct * (val / s_new) for val in new_w]
            if max_rel_err < 1e-6:
                break

    w = _project_caps(w, candidates, policy)
    if singular:
        return (
            w,
            "REGULARIZED_FALLBACK",
            "Covariance was singular/collinear; applied deterministic ridge regularization before risk-parity weighting.",
        )
    return w, "OPTIMAL", "Risk parity converged to comparable variance contributions within hard caps."


def _e4_objective(
    w: list[float],
    w0: list[float],
    candidates: list[AllocationCandidateInput],
    cov: list[list[float]],
    policy: AllocationPolicyConfig,
) -> tuple[float, float, float, float]:
    """Return (objective, expected_return_gross, uncertainty_penalty, turnover_cost_pct)."""
    cost_rate = 0.0 if policy.returns_are_net_of_cost else (policy.one_way_cost_bps / 10_000.0)
    mu_term = sum(w[i] * candidates[i].expected_return_gross for i in range(len(w)))
    total_var, _, _ = _variance_and_contribs(cov, w)
    unc_term = policy.uncertainty_penalty * sum(w[i] * candidates[i].uncertainty for i in range(len(w)))
    turn_cost = cost_rate * sum(abs(w[i] - w0[i]) for i in range(len(w)))
    obj = mu_term - policy.risk_aversion * total_var - unc_term - turn_cost
    return obj, mu_term, unc_term, turn_cost


def _solve_e4_constrained(
    candidates: list[AllocationCandidateInput],
    w0: list[float],
    cov: list[list[float]],
    policy: AllocationPolicyConfig,
    *,
    singular: bool,
    insufficient: bool,
) -> tuple[list[float], SolverStatus, str]:
    """Projected coordinate/gradient ascent for E4 constrained mean-variance-uncertainty optimizer."""
    n = len(candidates)
    if n == 0:
        return [], "OPTIMAL", "No eligible candidates; held 100% cash."

    # Check hard feasibility: sum of possible weights >= min_invested_pct and not forced infeasible.
    sectors: dict[str, int] = {}
    for c in candidates:
        sectors[c.sector] = sectors.get(c.sector, 0) + 1
    max_feasible = min(
        policy.max_invested_pct,
        sum(min(cnt * policy.stock_cap_pct, policy.sector_cap_pct) for cnt in sectors.values()),
    )
    if policy.force_infeasible or policy.min_invested_pct > max_feasible + ALLOCATION_TOL:
        # Deterministic feasible fallback: keep 100% cash (no new entries) without bypassing caps.
        return (
            [0.0] * n,
            "INFEASIBLE_FALLBACK",
            (
                f"Infeasible constraint set (min_invested={policy.min_invested_pct:.2%} > "
                f"max_feasible={max_feasible:.2%}). Held 100% cash; caps never bypassed."
            ),
        )

    if insufficient:
        w = _project_caps([policy.max_invested_pct / n] * n, candidates, policy)
        return (
            w,
            "INSUFFICIENT_HISTORY_FALLBACK",
            "Insufficient history for E4 covariance; fell back to capped equal-weight baseline.",
        )

    cost_rate = 0.0 if policy.returns_are_net_of_cost else (policy.one_way_cost_bps / 10_000.0)
    w = _project_caps([min(w0[i], policy.stock_cap_pct) for i in range(n)], candidates, policy)
    if sum(w) == 0.0:
        w = _project_caps([policy.max_invested_pct / n] * n, candidates, policy)

    # Projected gradient ascent with deterministic step decay.
    for step_idx in range(180):
        step = 0.25 / (1.0 + 0.04 * step_idx)
        sw = _mat_vec(cov, w)
        grad: list[float] = []
        for i in range(n):
            diff = w[i] - w0[i]
            subgrad_turn = 0.0 if abs(diff) < 1e-8 else (cost_rate if diff > 0 else -cost_rate)
            g = (
                candidates[i].expected_return_gross
                - 2.0 * policy.risk_aversion * sw[i]
                - policy.uncertainty_penalty * candidates[i].uncertainty
                - subgrad_turn
            )
            grad.append(g)
        cand = _project_caps([w[i] + step * grad[i] for i in range(n)], candidates, policy)
        cur_obj = _e4_objective(w, w0, candidates, cov, policy)[0]
        new_obj = _e4_objective(cand, w0, candidates, cov, policy)[0]
        if new_obj >= cur_obj - 1e-12:
            w = cand

    if singular:
        return (
            w,
            "REGULARIZED_FALLBACK",
            "E4 solved with regularized covariance (ridge applied) and hard exposure caps.",
        )
    return w, "OPTIMAL", "E4 constrained optimizer converged within stock, sector, and cash caps."


def _round_and_evaluate(
    method: AllocationMethod,
    proposed_w: list[float],
    w0: list[float],
    candidates: list[AllocationCandidateInput],
    cov: list[list[float]],
    policy: AllocationPolicyConfig,
    solver_status: SolverStatus,
    status_reason: str,
    *,
    singular: bool,
    insufficient: bool,
) -> MethodAllocationResult:
    """Round proposed weights down to integer shares, recheck cash + caps, and build row evidence."""
    n = len(candidates)
    cost_rate = policy.one_way_cost_bps / 10_000.0
    equity = policy.equity_inr

    # Floor share rounding ensuring affordable notional + incremental fee <= equity.
    proposed_shares = [int(math.floor((proposed_w[i] * equity) / candidates[i].price_inr)) for i in range(n)]
    achieved_shares = list(proposed_shares)

    def _cash_after_fees(shares: list[int]) -> tuple[float, float]:
        notional = sum(shares[i] * candidates[i].price_inr for i in range(n))
        fees = sum(
            abs(shares[i] - candidates[i].current_shares) * candidates[i].price_inr * cost_rate
            for i in range(n)
        )
        return equity - notional - fees, fees

    # Deterministically trim highest-index positive share deltas if rounded cost exceeds cash.
    cash_bal, _ = _cash_after_fees(achieved_shares)
    guard = 0
    while cash_bal < -1e-6 and guard < 10_000:
        guard += 1
        trimmed = False
        for i in sorted(range(n), key=lambda idx: candidates[idx].symbol, reverse=True):
            if achieved_shares[i] > candidates[i].current_shares and achieved_shares[i] > 0:
                achieved_shares[i] -= 1
                trimmed = True
                break
        if not trimmed:
            for i in sorted(range(n), key=lambda idx: candidates[idx].symbol, reverse=True):
                if achieved_shares[i] > 0:
                    achieved_shares[i] -= 1
                    trimmed = True
                    break
        if not trimmed:
            break
        cash_bal, _ = _cash_after_fees(achieved_shares)

    achieved_w = [(achieved_shares[i] * candidates[i].price_inr) / equity for i in range(n)]
    cash_bal, total_fee_inr = _cash_after_fees(achieved_shares)
    total_fee_pct = total_fee_inr / equity

    # Verify constraints strictly after rounding.
    violations: list[str] = []
    for i, c in enumerate(candidates):
        if achieved_w[i] > policy.stock_cap_pct + ALLOCATION_TOL:
            violations.append(f"STOCK_CAP:{c.symbol}:{achieved_w[i]:.4f}>{policy.stock_cap_pct:.4f}")
    sec_totals: dict[str, float] = {}
    for i, c in enumerate(candidates):
        sec_totals[c.sector] = sec_totals.get(c.sector, 0.0) + achieved_w[i]
    for sec, tot in sorted(sec_totals.items()):
        if tot > policy.sector_cap_pct + ALLOCATION_TOL:
            violations.append(f"SECTOR_CAP:{sec}:{tot:.4f}>{policy.sector_cap_pct:.4f}")
    if cash_bal < -1e-6:
        violations.append(f"NEGATIVE_CASH:{cash_bal:.2f}")
    invested_ach = sum(achieved_w)
    cash_weight_ach = (equity - sum(achieved_shares[i] * candidates[i].price_inr for i in range(n))) / equity
    weight_sum = invested_ach + cash_weight_ach
    if abs(weight_sum - 1.0) > ALLOCATION_TOL:
        violations.append(f"SUM_NEQ_ONE:{weight_sum:.6f}")

    total_var, var_contribs, var_shares = _variance_and_contribs(cov, achieved_w)
    obj_val, mu_term, unc_term, turn_cost_pct = _e4_objective(achieved_w, w0, candidates, cov, policy)
    double_charge_ok = not policy.returns_are_net_of_cost or turn_cost_pct == 0.0

    rows: list[AssetAllocationRow] = []
    for i, c in enumerate(candidates):
        notes: list[str] = []
        if proposed_shares[i] != achieved_shares[i]:
            notes.append(f"CASH_ROUND_TRIM:{proposed_shares[i]}->{achieved_shares[i]}")
        if abs(achieved_w[i] - policy.stock_cap_pct) <= 1e-4:
            notes.append("AT_STOCK_CAP")
        if abs(sec_totals[c.sector] - policy.sector_cap_pct) <= 1e-4:
            notes.append("SECTOR_BOUND")
        t_weight = abs(achieved_w[i] - w0[i])
        t_cost_inr = abs(achieved_shares[i] - c.current_shares) * c.price_inr * cost_rate
        u_pen = policy.uncertainty_penalty * achieved_w[i] * c.uncertainty
        net_obj = achieved_w[i] * c.expected_return_gross - u_pen - (t_cost_inr / equity)
        rows.append(
            AssetAllocationRow(
                symbol=c.symbol,
                sector=c.sector,
                price_inr=c.price_inr,
                current_weight=round(w0[i], 6),
                proposed_weight=round(proposed_w[i], 6),
                achieved_weight=round(achieved_w[i], 6),
                proposed_shares=proposed_shares[i],
                achieved_shares=achieved_shares[i],
                notional_inr=round(achieved_shares[i] * c.price_inr, 2),
                turnover_weight=round(t_weight, 6),
                turnover_cost_inr=round(t_cost_inr, 2),
                marginal_variance_contrib=round(var_contribs[i], 10),
                variance_contrib_share=round(var_shares[i], 6),
                expected_return_gross=round(c.expected_return_gross, 6),
                uncertainty_penalty_term=round(u_pen, 6),
                net_objective_contrib=round(net_obj, 6),
                constraint_notes=tuple(notes),
            )
        )

    return MethodAllocationResult(
        method=method,
        solver_status=solver_status,
        status_reason=status_reason,
        horizon_sessions=policy.horizon_sessions,
        covariance_singular=singular,
        insufficient_history=insufficient,
        portfolio_variance=round(total_var, 10),
        portfolio_vol=round(math.sqrt(total_var), 6),
        expected_return_gross=round(mu_term, 6),
        uncertainty_penalty_total=round(unc_term, 6),
        turnover_cost_inr=round(total_fee_inr, 2),
        turnover_cost_pct=round(total_fee_pct, 6),
        objective_value=round(obj_val, 6),
        double_charge_check_ok=double_charge_ok,
        invested_weight_proposed=round(sum(proposed_w), 6),
        invested_weight_achieved=round(invested_ach, 6),
        cash_weight_achieved=round(cash_weight_ach, 6),
        cash_balance_inr=round(cash_bal, 2),
        weight_plus_cash_sum=round(weight_sum, 6),
        constraints_verified_after_rounding=len(violations) == 0,
        constraint_violations=tuple(violations),
        assets=tuple(rows),
    )


def _isolate_e5_risk(
    e4_result: MethodAllocationResult,
    candidates: list[AllocationCandidateInput],
    policy: AllocationPolicyConfig,
) -> E5RiskIsolationReport:
    """Compare E4 achieved positions against E5 layered risk controls on the same run."""
    cost_rate = policy.one_way_cost_bps / 10_000.0
    equity = policy.equity_inr
    daily_gate_active = policy.e5_current_daily_loss_pct >= policy.e5_daily_loss_gate_pct
    throttle_active = policy.e5_current_drawdown_pct >= policy.e5_drawdown_throttle_pct
    risk_mult = policy.e5_throttle_multiplier if throttle_active else 1.0
    risk_budget_inr = equity * policy.e4_baseline_risk_budget_pct * risk_mult

    diffs: list[E5TradeDiff] = []
    e4_turnover_inr = 0.0
    e5_turnover_inr = 0.0
    e4_fees_inr = 0.0
    e5_fees_inr = 0.0
    blocked = 0
    resized = 0
    protective_exits = 0
    missed_gains_inr = 0.0

    # Simple realized window drawdown proxy based on adverse realized returns * position notional.
    e4_loss_sum = 0.0
    e5_loss_sum = 0.0

    row_by_sym = {r.symbol: r for r in e4_result.assets}
    for c in candidates:
        row = row_by_sym[c.symbol]
        e4_sh = row.achieved_shares
        e5_sh = e4_sh
        status: TradeDiffStatus = "UNCHANGED"
        reason = "Passed all E5 layered risk checks."

        if c.mandatory_exit and c.current_shares > 0:
            e5_sh = 0
            status = "PROTECTIVE_EXIT"
            reason = "Mandatory protective exit outranks optimizer target."
            protective_exits += 1
        elif e4_sh > c.current_shares:
            if daily_gate_active:
                e5_sh = c.current_shares
                status = "BLOCKED"
                reason = (
                    f"Daily loss gate ({policy.e5_current_daily_loss_pct:.2%} >= "
                    f"{policy.e5_daily_loss_gate_pct:.2%}) blocked new entry."
                )
                blocked += 1
            elif c.sector in policy.e5_blocked_sectors:
                e5_sh = c.current_shares
                status = "BLOCKED"
                reason = f"Sector concentration gate blocked addition in {c.sector}."
                blocked += 1
            else:
                max_risk_sh = int(math.floor(risk_budget_inr / (c.stop_distance_inr + c.price_inr * cost_rate)))
                if max_risk_sh < e4_sh:
                    e5_sh = max(c.current_shares, max_risk_sh)
                    if e5_sh == c.current_shares:
                        status = "BLOCKED"
                        reason = (
                            f"E5 risk budget (mult={risk_mult:.2f}) left 0 incremental shares "
                            f"at stop distance ₹{c.stop_distance_inr:.2f}."
                        )
                        blocked += 1
                    else:
                        status = "RESIZED"
                        reason = (
                            f"E5 drawdown/volatility sizing (mult={risk_mult:.2f}) "
                            f"capped shares from {e4_sh} to {e5_sh}."
                        )
                        resized += 1

        e4_not = e4_sh * c.price_inr
        e5_not = e5_sh * c.price_inr
        e4_turn = abs(e4_sh - c.current_shares) * c.price_inr
        e5_turn = abs(e5_sh - c.current_shares) * c.price_inr
        fee_e4 = e4_turn * cost_rate
        fee_e5 = e5_turn * cost_rate
        e4_turnover_inr += e4_turn
        e5_turnover_inr += e5_turn
        e4_fees_inr += fee_e4
        e5_fees_inr += fee_e5

        # Missed gains only count positive foregone returns when E5 reduced exposure relative to E4.
        delta_not = e4_not - e5_not
        mg = max(0.0, delta_not * c.realized_window_return) if delta_not > 0.0 else 0.0
        missed_gains_inr += mg

        if c.realized_window_return < 0.0:
            e4_loss_sum += e4_not * abs(c.realized_window_return)
            e5_loss_sum += e5_not * abs(c.realized_window_return)

        diffs.append(
            E5TradeDiff(
                symbol=c.symbol,
                sector=c.sector,
                e4_shares=e4_sh,
                e5_shares=e5_sh,
                delta_shares=e5_sh - e4_sh,
                status=status,
                reason=reason,
                e4_notional_inr=round(e4_not, 2),
                e5_notional_inr=round(e5_not, 2),
                missed_gain_inr=round(mg, 2),
                fee_e4_inr=round(fee_e4, 2),
                fee_e5_inr=round(fee_e5, 2),
            )
        )

    e4_dd = e4_loss_sum / equity
    e5_dd = e5_loss_sum / equity
    # Confirm single-charge reconciliation matches E4's turnover fees within tolerance.
    dup_ok = abs(e4_fees_inr - e4_result.turnover_cost_inr) <= 0.05

    return E5RiskIsolationReport(
        e4_turnover_inr=round(e4_turnover_inr, 2),
        e5_turnover_inr=round(e5_turnover_inr, 2),
        turnover_reduction_inr=round(e4_turnover_inr - e5_turnover_inr, 2),
        e4_fees_inr=round(e4_fees_inr, 2),
        e5_fees_inr=round(e5_fees_inr, 2),
        blocked_trade_count=blocked,
        resized_trade_count=resized,
        protective_exit_count=protective_exits,
        e4_drawdown_pct=round(e4_dd, 6),
        e5_drawdown_pct=round(e5_dd, 6),
        drawdown_improvement_pct=round(e4_dd - e5_dd, 6),
        missed_gains_inr=round(missed_gains_inr, 2),
        missed_gains_pct=round(missed_gains_inr / equity, 6),
        duplicate_fee_check_ok=dup_ok,
        trade_diffs=tuple(diffs),
    )


def compare_allocations(
    candidates: list[AllocationCandidateInput],
    policy: AllocationPolicyConfig,
    *,
    report_id: str,
    as_of_date: date,
    mode: Literal["success", "failure"] = "success",
    note: str = "",
) -> AllocationComparisonReport:
    """Compare Equal Weight, Risk Parity, E4 Constrained, and E5 Risk Isolation deterministically."""
    _validate_policy(policy)
    ordered = sorted(candidates, key=lambda c: c.symbol)
    w0 = [(c.current_shares * c.price_inr) / policy.equity_inr for c in ordered]

    cov, singular, insufficient, min_var = _compute_covariance(
        ordered,
        policy.horizon_sessions,
        policy.min_history_sessions,
        policy.ridge_eps,
    )

    eq_w, eq_status, eq_reason = _solve_equal_weight(ordered, policy)
    rp_w, rp_status, rp_reason = _solve_risk_parity(
        ordered, cov, policy, singular=singular, insufficient=insufficient
    )
    e4_w, e4_status, e4_reason = _solve_e4_constrained(
        ordered, w0, cov, policy, singular=singular, insufficient=insufficient
    )

    eq_res = _round_and_evaluate(
        "EQUAL_WEIGHT", eq_w, w0, ordered, cov, policy, eq_status, eq_reason,
        singular=singular, insufficient=insufficient,
    )
    rp_res = _round_and_evaluate(
        "RISK_PARITY", rp_w, w0, ordered, cov, policy, rp_status, rp_reason,
        singular=singular, insufficient=insufficient,
    )
    e4_res = _round_and_evaluate(
        "E4_CONSTRAINED", e4_w, w0, ordered, cov, policy, e4_status, e4_reason,
        singular=singular, insufficient=insufficient,
    )

    e5_iso = _isolate_e5_risk(e4_res, ordered, policy)
    cov_dict = {
        ordered[i].symbol: {
            ordered[j].symbol: round(cov[i][j], 10) for j in range(len(ordered))
        }
        for i in range(len(ordered))
    }

    return AllocationComparisonReport(
        report_id=report_id,
        as_of_date=as_of_date,
        partition="SYNTHETIC",
        mode=mode,
        note=note,
        policy=policy,
        covariance_matrix=cov_dict,
        covariance_eigen_min_approx=min_var,
        methods=(eq_res, rp_res, e4_res),
        e5_isolation=e5_iso,
    )


def _synth_series(base: float, amp: float, phase: float, length: int = 24) -> tuple[float, ...]:
    return tuple(
        round(base + amp * math.sin((i + phase) * 0.7) + (amp * 0.35) * math.cos(i * 1.3 + phase), 5)
        for i in range(length)
    )


def build_allocation_success_fixture() -> AllocationComparisonReport:
    """Deterministic multi-sector NSE-style fixture comparing EW, RP, E4, and E5 isolation."""
    candidates = [
        AllocationCandidateInput(
            symbol="HDFCBANK",
            sector="BANKING",
            price_inr=1650.0,
            current_shares=0,
            expected_return_gross=0.022,
            uncertainty=0.011,
            stop_distance_inr=42.0,
            daily_returns=_synth_series(0.0008, 0.009, 0.3, 24),
            realized_window_return=0.025,
        ),
        AllocationCandidateInput(
            symbol="ICICIBANK",
            sector="BANKING",
            price_inr=1120.0,
            current_shares=0,
            expected_return_gross=0.019,
            uncertainty=0.014,
            stop_distance_inr=36.0,
            daily_returns=_synth_series(0.0005, 0.012, 1.4, 24),
            realized_window_return=-0.032,
        ),
        AllocationCandidateInput(
            symbol="INFY",
            sector="IT",
            price_inr=1500.0,
            current_shares=20,
            expected_return_gross=0.026,
            uncertainty=0.010,
            stop_distance_inr=38.0,
            daily_returns=_synth_series(0.0010, 0.008, 2.2, 24),
            realized_window_return=0.031,
        ),
        AllocationCandidateInput(
            symbol="RELIANCE",
            sector="ENERGY",
            price_inr=2800.0,
            current_shares=0,
            expected_return_gross=0.014,
            uncertainty=0.018,
            stop_distance_inr=78.0,
            daily_returns=_synth_series(0.0003, 0.016, 3.1, 24),
            realized_window_return=-0.041,
        ),
        AllocationCandidateInput(
            symbol="TCS",
            sector="IT",
            price_inr=3900.0,
            current_shares=10,
            expected_return_gross=0.009,
            uncertainty=0.009,
            stop_distance_inr=65.0,
            daily_returns=_synth_series(0.0006, 0.007, 4.0, 24),
            realized_window_return=0.012,
            mandatory_exit=True,
        ),
    ]
    policy = AllocationPolicyConfig(
        equity_inr=1_000_000.0,
        horizon_sessions=10,
        min_history_sessions=20,
        stock_cap_pct=0.15,
        sector_cap_pct=0.30,
        max_invested_pct=0.70,
        min_invested_pct=0.0,
        risk_aversion=2.5,
        uncertainty_penalty=0.6,
        one_way_cost_bps=10.0,
        returns_are_net_of_cost=False,
        e4_baseline_risk_budget_pct=0.005,
        e5_daily_loss_gate_pct=0.02,
        e5_current_daily_loss_pct=0.0,
        e5_drawdown_throttle_pct=0.06,
        e5_current_drawdown_pct=0.065,
        e5_throttle_multiplier=0.5,
        e5_blocked_sectors=("ENERGY",),
    )
    return compare_allocations(
        candidates,
        policy,
        report_id="fx-str-017-allocation-success",
        as_of_date=date(2024, 6, 14),
        mode="success",
        note="Synthetic 5-stock NSE-style comparison exercising Equal Weight, Risk Parity, E4 optimizer, rounded cash check, and E5 layered risk isolation.",
    )


def build_allocation_failure_fixture() -> AllocationComparisonReport:
    """Deterministic failure fixture exercising singular covariance, infeasible solver, and E5 daily-loss gate."""
    collinear = _synth_series(0.0004, 0.011, 0.5, 24)
    candidates = [
        AllocationCandidateInput(
            symbol="ALPHA",
            sector="FINANCE",
            price_inr=1000.0,
            current_shares=0,
            expected_return_gross=0.020,
            uncertainty=0.015,
            stop_distance_inr=30.0,
            daily_returns=collinear,
            realized_window_return=-0.025,
        ),
        AllocationCandidateInput(
            symbol="BETA",
            sector="FINANCE",
            price_inr=1000.0,
            current_shares=0,
            expected_return_gross=0.018,
            uncertainty=0.015,
            stop_distance_inr=30.0,
            daily_returns=collinear,
            realized_window_return=-0.025,
        ),
    ]
    policy = AllocationPolicyConfig(
        equity_inr=1_000_000.0,
        horizon_sessions=10,
        min_history_sessions=20,
        stock_cap_pct=0.15,
        sector_cap_pct=0.30,
        max_invested_pct=0.30,
        min_invested_pct=0.60,
        risk_aversion=2.5,
        uncertainty_penalty=0.6,
        one_way_cost_bps=10.0,
        returns_are_net_of_cost=False,
        e5_daily_loss_gate_pct=0.02,
        e5_current_daily_loss_pct=0.024,
        e5_drawdown_throttle_pct=0.06,
        e5_current_drawdown_pct=0.07,
        e5_throttle_multiplier=0.5,
    )
    # Note: min_invested_pct (0.60) > max_invested_pct (0.30) would fail _validate_policy;
    # set max_invested_pct=0.70 while sector_cap=0.30 makes the optimizer infeasible deterministically.
    feasible_policy = policy.model_copy(update={"max_invested_pct": 0.70, "force_infeasible": True})
    return compare_allocations(
        candidates,
        feasible_policy,
        report_id="fx-str-017-allocation-infeasible",
        as_of_date=date(2024, 6, 14),
        mode="failure",
        note="Synthetic failure fixture: collinear singular covariance triggers ridge regularization for Risk Parity; infeasible min_invested > sector cap forces E4 cash fallback without bypassing caps.",
    )


def save_allocation_report(
    report: AllocationComparisonReport,
    out_dir: Path | str = DEFAULT_ALLOCATION_DIR,
) -> Path:
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    path = target / f"{report.report_id}.json"
    path.write_text(json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True) + "\n")
    return path
