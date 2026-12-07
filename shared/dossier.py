"""Small helpers for dossiers that are built from public information only ("public-data mode")."""


def is_public(d: dict) -> bool:
    return d.get("_mode") == "public"


def base_monthly_revenue(d: dict):
    """True MRR when the company supplied it; otherwise approximate monthly revenue from public filings."""
    return d.get("mrr_end") or (d.get("reported") or {}).get("approx_monthly_revenue_usd")
