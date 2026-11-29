import copy
import json
import sys

from agents.ai_opportunity.ai_math import ai_scenarios
from agents.orchestrator.run import main
from intake.validate import validate_dossier


def _row(rows, **kw):
    return next(r for r in rows if all(r[k] == v for k, v in kw.items()))


def test_addon_scenarios_known_values(sample):
    s = ai_scenarios(sample)
    r = _row(s["addon_scenarios"], addon_price_pct_of_arpa=10, attach_rate_pct=10, serving_cost_pct_of_ai_revenue=20)
    assert (r["ai_mrr"], r["ai_arr"], r["gross_profit_arr"]) == (5_000, 60_000, 48_000)
    assert r["blended_gross_margin_pct_after"] == 78.0
    r = _row(s["addon_scenarios"], addon_price_pct_of_arpa=20, attach_rate_pct=20, serving_cost_pct_of_ai_revenue=40)
    assert (r["ai_arr"], r["gross_profit_arr"], r["blended_gross_margin_pct_after"]) == (240_000, 144_000, 77.3)
    assert len(s["addon_scenarios"]) == 12


def test_high_serving_cost_dilutes_margin(sample):
    s = ai_scenarios(sample)
    assert all(r["blended_gross_margin_pct_after"] < 78.5 for r in s["addon_scenarios"])
    assert _row(s["addon_scenarios"], addon_price_pct_of_arpa=20, attach_rate_pct=20,
                serving_cost_pct_of_ai_revenue=40)["blended_gross_margin_pct_after"] < 78


def test_retention_and_break_even(sample):
    s = ai_scenarios(sample)
    assert _row(s["retention_scenarios"], relative_churn_reduction_pct=10)["saved_arr"] == 114_000
    assert _row(s["break_even_pricing"], serving_cost_per_account_month=5, target_gross_margin_pct=80)["required_price_per_account_month"] == 25.0


def test_every_scenario_set_states_its_assumptions(sample):
    assert len(ai_scenarios(sample)["assumptions"]) >= 3


def test_support_deflection_only_with_real_inputs(sample):
    assert "support_deflection" not in ai_scenarios(sample)
    d = copy.deepcopy(sample)
    d["ai_inputs"] = {"support_tickets_per_month": 1000, "cost_per_ticket": 6, "inference_cost_per_active_account_month": 4, "target_gross_margin": 0.8}
    s = ai_scenarios(d)
    assert _row(s["support_deflection"], deflection_rate_pct=20)["annual_saving"] == 14_400
    assert s["break_even_pricing"] == [{"serving_cost_per_account_month": 4, "target_gross_margin_pct": 80,
                                        "required_price_per_account_month": 20.0}]


def test_math_degrades_gracefully_with_missing_data():
    s = ai_scenarios({"company": "x"})
    assert "addon_scenarios" not in s and "retention_scenarios" not in s and s["break_even_pricing"]


def test_validator_checks_the_optional_ai_block(sample):
    ok = copy.deepcopy(sample); ok["ai_inputs"] = {"cost_per_ticket": 6, "target_gross_margin": 0.8}
    assert validate_dossier(ok)["errors"] == []
    bad = copy.deepcopy(sample); bad["ai_inputs"] = {"cost_per_ticket": -1, "target_gross_margin": 80}
    errs = " | ".join(validate_dossier(bad)["errors"])
    assert "cost_per_ticket" in errs and "target_gross_margin" in errs


def test_focus_ai_adds_the_stage_and_steers_prioritization(fake_api, monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "argv", ["o", "examples/company_dossier_sample.json", "--focus", "ai", "--client", "Acme",
                                      "--runs-dir", str(tmp_path / "runs"), "--no-log"])
    main()
    run_dir = next((tmp_path / "runs" / "acme").iterdir())
    manifest = json.loads((run_dir / "manifest.json").read_text())
    assert [s["name"] for s in manifest["stages"]] == ["Company Diagnostic", "AI Opportunity", "Prioritization", "PRD"]
    assert all(not s["missing"] for s in manifest["stages"])
    assert (run_dir / "ai_opportunity_report.md").exists()
    prio_input = (run_dir / "prioritization_input.md").read_text()
    assert "Planning focus: AI" in prio_input and "# AI Opportunity report" in prio_input


def test_full_run_with_ai_focus_feeds_every_later_stage(fake_api, monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "argv", ["o", "examples/company_dossier_sample.json", "--full", "--focus", "ai",
                                      "--client", "Acme", "--runs-dir", str(tmp_path / "runs"), "--no-log"])
    main()
    run_dir = next((tmp_path / "runs" / "acme").iterdir())
    manifest = json.loads((run_dir / "manifest.json").read_text())
    names = [s["name"] for s in manifest["stages"]]
    assert len(names) == 11 and names.index("AI Opportunity") == names.index("Pricing & Billing") + 1
    assert all(not s["missing"] and not s["truncated"] for s in manifest["stages"])
    reviewer_msg = next(c["messages"][0]["content"] for c in fake_api.calls if "### STAGE: AI Opportunity" in c["messages"][0]["content"])
    assert "AI Opportunity" in reviewer_msg
    assert (run_dir / "deliverables" / "report.docx").exists()
