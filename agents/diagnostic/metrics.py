"""Deterministic SaaS metrics. The LLM interprets these; it does not calculate them."""
import re

from shared.dossier import is_public


def _div(a, b):
    try:
        return a / b if b else None
    except TypeError:
        return None


def _annualize(monthly_pct: float) -> float:
    """Annual churn from an average monthly churn rate, both in percent."""
    return (1 - (1 - monthly_pct / 100) ** 12) * 100


def compute_public_metrics(d: dict) -> dict:
    """Metrics for public-data mode: only what filings disclose, plus clearly derived values."""
    r = d.get("reported") or {}
    m = {"public_basis": True}
    if r.get("revenue_fy_usd"):
        m["revenue_fy_usd"] = r["revenue_fy_usd"]
    if r.get("revenue_latest_quarter_usd"):
        m["annualized_revenue_run_rate_usd"] = r["revenue_latest_quarter_usd"] * 4
    segs = []
    for seg in r.get("segments") or []:
        rev = seg.get("revenue_fy_usd")
        s = {"name": seg.get("name", "Segment")}
        nde = seg.get("net_dollar_expansion_pct")
        if nde is not None:
            s["net_dollar_expansion_pct"] = nde
            s["net_expansion_gap_to_100_pct"] = round(max(0, 100 - nde), 1)
            if rev:
                s["revenue_gap_to_100_pct_usd_approx"] = round(rev * s["net_expansion_gap_to_100_pct"] / 100)
        p = seg.get("avg_monthly_churn_pct")
        if p:
            s["avg_monthly_churn_pct"] = p
            s["annualized_churn_pct"] = round(_annualize(p), 1)
            s["implied_avg_lifetime_months"] = round(100 / p, 1)
            if rev:
                s["revenue_exposed_to_churn_usd"] = round(rev * _annualize(p) / 100)
                s["churn_cut_exposure_reduction_usd"] = {
                    f"{cut}_pt": round(rev * (_annualize(p) - _annualize(p - cut)) / 100)
                    for cut in (0.3, 0.5, 0.8) if p - cut > 0}
        if seg.get("pct_mrr_from_16m_plus_customers") is not None:
            s["pct_mrr_from_16m_plus_customers"] = seg["pct_mrr_from_16m_plus_customers"]
        segs.append(s)
    if segs:
        m["segment_metrics"] = segs
    return m


def compute_metrics(d: dict) -> dict:
    if is_public(d):
        return compute_public_metrics(d)
    m = {}
    start = d.get("mrr_start")
    end = d.get("mrr_end")
    exp = d.get("expansion_mrr", 0) or 0
    con = d.get("contraction_mrr", 0) or 0
    churn = d.get("churned_mrr", 0) or 0
    new = d.get("new_mrr", 0) or 0

    if end is not None:
        m["arr_end"] = end * 12
    if start and end is not None:
        m["arr_growth_pct"] = round((end - start) / start * 100, 1)
        m["nrr_pct"] = round((start + exp - con - churn) / start * 100, 1)
        m["grr_pct"] = round((start - con - churn) / start * 100, 1)
        m["mrr_bridge_check"] = start + new + exp - con - churn - end  # should be 0
    if start:
        m["churned_mrr_pct_of_start"] = round(churn / start * 100, 1)
        m["expansion_mrr_pct_of_start"] = round(exp / start * 100, 1)

    share = d.get("involuntary_churn_share")
    if share is not None and churn:
        m["involuntary_churned_mrr"] = round(churn * share)
        m["involuntary_churn_annualized_arr_at_risk"] = round(churn * share * 12)

    cs, ce = d.get("customers_start"), d.get("customers_end")
    cc = d.get("churned_customers")
    if ce and end:
        m["arpa_monthly"] = round(end / ce, 1)
    if cs and cc is not None:
        m["logo_churn_pct"] = round(cc / cs * 100, 1)

    cac = d.get("blended_cac")
    gm = d.get("gross_margin")
    arpa = m.get("arpa_monthly")
    if cac and arpa and gm:
        m["cac_payback_months"] = round(cac / (arpa * gm), 1)
        monthly_churn = d.get("monthly_logo_churn")
        if monthly_churn is None and m.get("logo_churn_pct") is not None:
            monthly_churn = (m["logo_churn_pct"] / 100) / 12
        if monthly_churn:
            m["ltv"] = round(arpa * gm / monthly_churn)
            m["ltv_to_cac"] = round(m["ltv"] / cac, 1)

    f = d.get("funnel") or {}
    if f.get("visitors") and f.get("signups"):
        m["visitor_to_signup_pct"] = round(f["signups"] / f["visitors"] * 100, 2)
    if f.get("signups") and f.get("activated"):
        m["signup_to_activated_pct"] = round(f["activated"] / f["signups"] * 100, 1)
    if f.get("activated") and f.get("paid"):
        m["activated_to_paid_pct"] = round(f["paid"] / f["activated"] * 100, 1)
    return m
