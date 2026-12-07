"""Deterministic AI-opportunity scenarios. The LLM interprets these; it does not calculate them.

Anything not found in the dossier is an ILLUSTRATIVE ASSUMPTION and is labeled as such in the output.
Optional dossier block `ai_inputs` (all fields optional):
  inference_cost_per_active_account_month   USD
  target_gross_margin                       fraction, e.g. 0.8
  support_tickets_per_month                 count
  cost_per_ticket                           USD
"""


from shared.dossier import base_monthly_revenue, is_public


def ai_scenarios(d: dict) -> dict:
    out = {"assumptions": []}
    ai = d.get("ai_inputs") or {}
    mrr, cust = base_monthly_revenue(d), d.get("customers_end")
    gm = d.get("gross_margin")

    # 1) AI add-on: price as % of ARPA, share of customers who buy it, serving cost as % of AI revenue
    if mrr:
        if cust:
            out["arpa_monthly"] = round(mrr / cust, 1)
        rows = []
        for price_pct in (10, 20):
            for attach in (5, 10, 20):
                for cost_pct in (20, 40):
                    ai_mrr = mrr * (attach / 100) * (price_pct / 100)  # customers * attach * ARPA * price% = mrr * attach * price%
                    gp = ai_mrr * (1 - cost_pct / 100)
                    row = {
                        "addon_price_pct_of_arpa": price_pct,
                        "attach_rate_pct": attach,
                        "serving_cost_pct_of_ai_revenue": cost_pct,
                        "ai_mrr": round(ai_mrr),
                        "ai_arr": round(ai_mrr * 12),
                        "gross_profit_arr": round(gp * 12),
                    }
                    if gm is not None:
                        row["blended_gross_margin_pct_after"] = round((mrr * gm + gp) / (mrr + ai_mrr) * 100, 1)
                    rows.append(row)
        out["addon_scenarios"] = rows
        out["assumptions"].append(
            "Add-on prices of 10% and 20% of current average revenue per account, attach rates of 5/10/20% and serving costs of "
            "20% and 40% of AI revenue are illustrative, not benchmarks. Real willingness to pay and cost must be tested.")

    # 2) AI retention feature: relative reduction of churned MRR
    churned = d.get("churned_mrr")
    if churned:
        out["retention_scenarios"] = [
            {"relative_churn_reduction_pct": r, "saved_mrr": round(churned * r / 100),
             "saved_arr": round(churned * r / 100 * 12)} for r in (5, 10, 15)]
        out["assumptions"].append(
            "Churn reductions of 5/10/15% attributable to an AI feature are illustrative. Churn also has non-AI causes "
            "(for example failed payments), which a non-AI fix may address more cheaply.")

    # 3) Break-even price for a given inference cost per account per month
    costs = [ai["inference_cost_per_active_account_month"]] if ai.get("inference_cost_per_active_account_month") else [2, 5, 10, 20]
    margins = [ai["target_gross_margin"]] if ai.get("target_gross_margin") else [0.7, 0.8]
    out["break_even_pricing"] = [
        {"serving_cost_per_account_month": c, "target_gross_margin_pct": round(m * 100),
         "required_price_per_account_month": round(c / (1 - m), 2)}
        for c in costs for m in margins if m < 1]
    if not ai.get("inference_cost_per_active_account_month"):
        out["assumptions"].append("Serving costs of $2/$5/$10/$20 per account per month are illustrative. Replace with measured inference cost.")

    # 4) Support deflection (only with real inputs)
    tickets, cpt = ai.get("support_tickets_per_month"), ai.get("cost_per_ticket")
    if tickets and cpt:
        out["support_deflection"] = [
            {"deflection_rate_pct": r, "monthly_saving": round(tickets * cpt * r / 100),
             "annual_saving": round(tickets * cpt * r / 100 * 12)} for r in (10, 20, 30)]
        out["assumptions"].append("Deflection rates of 10/20/30% are illustrative. Deflected tickets may carry some residual handling cost.")

    if is_public(d):
        out["assumptions"].append("Public-data mode: the base is approximate monthly revenue from public filings (quarterly revenue divided by 3), not true recurring revenue, and no customer-level data is available.")
    out["ai_inputs_used"] = ai
    return out
