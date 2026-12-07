import copy
import json
import sys

from pptx import Presentation

from agents.ai_opportunity.ai_math import ai_scenarios
from agents.deliverables.deck import build_deck, public_scorecard_rows
from agents.deliverables.schema import validate
from agents.diagnostic.metrics import compute_metrics
from agents.orchestrator.run import main
from agents.pricing_billing.pricing_math import pricing_scenarios
from intake.validate import validate_dossier
from tests.fakes import presenter_json

ZOOM = "examples/public_zoom_dossier.json"


def zoom():
    return json.load(open(ZOOM))


def errors(d):
    return " | ".join(validate_dossier(d)["errors"])


def test_zoom_dossier_is_valid_and_warns_to_verify():
    res = validate_dossier(zoom())
    assert res["errors"] == []
    assert any("verify every figure" in w for w in res["warnings"])
    assert not any("consent" in w for w in res["warnings"])  # no company supplied anything


def test_public_mode_needs_sources_and_reported_numbers():
    d = zoom(); d["sources"] = []
    assert "needs 'sources'" in errors(d)
    d = zoom(); d["sources"][0]["url"] = "not-a-link"
    assert "sources[0]" in errors(d)
    d = zoom(); d["reported"] = {}
    assert "'reported' block" in errors(d)
    d = zoom(); d["reported"]["segments"][1]["avg_monthly_churn_pct"] = 290
    assert "between 0 and 100" in errors(d)


def test_public_mode_does_not_demand_the_revenue_bridge():
    d = zoom()
    assert "mrr_start" not in d and validate_dossier(d)["errors"] == []


def test_long_digits_in_source_urls_are_not_mistaken_for_personal_data():
    assert "Possible" not in errors(zoom())  # the SEC url contains an 18-digit filing number


def test_personal_data_is_still_blocked_in_public_mode():
    d = zoom(); d["qualitative"].append("Contact jane@example.com")
    assert "Possible email" in errors(d)


def test_public_metrics_are_computed_in_code():
    m = compute_metrics(zoom())
    assert m["public_basis"] is True and m["annualized_revenue_run_rate_usd"] == 1_290_600_000 * 4
    ent = next(s for s in m["segment_metrics"] if s["name"] == "Enterprise")
    onl = next(s for s in m["segment_metrics"] if s["name"] == "Online")
    assert ent["net_expansion_gap_to_100_pct"] == 1.0 and ent["revenue_gap_to_100_pct_usd_approx"] == round(2_934_100_000 * 0.01)
    annual = (1 - (1 - 0.029) ** 12) * 100
    assert onl["annualized_churn_pct"] == round(annual, 1) and 29 < onl["annualized_churn_pct"] < 30
    assert onl["implied_avg_lifetime_months"] == 34.5
    assert onl["revenue_exposed_to_churn_usd"] == round(1_934_700_000 * annual / 100)
    cuts = onl["churn_cut_exposure_reduction_usd"]
    assert 0 < cuts["0.3_pt"] < cuts["0.5_pt"] < cuts["0.8_pt"]


def test_scenario_math_degrades_gracefully_without_company_data():
    ai = ai_scenarios(zoom())
    row = next(r for r in ai["addon_scenarios"] if r["addon_price_pct_of_arpa"] == 10 and r["attach_rate_pct"] == 10
               and r["serving_cost_pct_of_ai_revenue"] == 20)
    assert row["ai_mrr"] == round(430_200_000 * 0.10 * 0.10) and "arpa_monthly" not in ai
    assert any("Public-data mode" in a for a in ai["assumptions"])
    pr = pricing_scenarios(zoom())
    assert "price_increase" in pr and "discount_reduction" not in pr and "annual_plan_shift" not in pr
    assert any("Public-data mode" in a for a in pr["assumptions"])


def test_deck_says_public_information_and_labels_every_row(tmp_path):
    m = compute_metrics(zoom())
    rows = public_scorecard_rows(m)
    assert rows and all(r[2].startswith(("Reported", "Computed")) for r in rows)
    deck, _ = validate(json.loads(presenter_json()))
    path = tmp_path / "d.pptx"
    build_deck(deck, m, "Zoom", str(path))
    prs = Presentation(str(path))
    text = " ".join(sh.text_frame.text for sl in prs.slides for sh in sl.shapes if sh.has_text_frame)
    assert "public filings and releases" in text and "Basis" in " ".join(
        c.text for sl in prs.slides for sh in sl.shapes if sh.has_table for c in sh.table.rows[0].cells)
    assert "you supplied" not in text


def test_full_pipeline_runs_on_public_data(fake_api, monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "argv", ["o", ZOOM, "--full", "--focus", "ai", "--context", "examples/public_zoom_context.json",
                                      "--client", "Zoom public case", "--runs-dir", str(tmp_path / "runs"), "--no-log"])
    main()
    run_dir = next((tmp_path / "runs" / "zoom-public-case").iterdir())
    manifest = json.loads((run_dir / "manifest.json").read_text())
    assert manifest["status"] == "completed" and len(manifest["stages"]) == 11
    assert all(not s["missing"] and not s["truncated"] for s in manifest["stages"])
    assert (run_dir / "deliverables" / "deck.pptx").exists()
    # the presenter was told the basis is public information only
    presenter_msg = next(c["messages"][0]["content"] for c in fake_api.calls if c["system"].startswith("You are the Presenter"))
    assert "PUBLIC INFORMATION ONLY" in presenter_msg
