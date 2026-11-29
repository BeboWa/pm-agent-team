# Agent 12: AI Opportunity

**Job:** Find and size the ways AI could create new revenue, protect existing revenue, or lower cost for this company, and say plainly when a non-AI fix would do more.

**Inputs:** Company dossier (JSON, same file as the Company Diagnostic), optionally the Diagnostic report. The dossier may include an optional `ai_inputs` block (inference cost per account, support ticket volume and cost, target gross margin) to make the math specific.

**Process:**
1. `ai_math.py` computes the scenario tables in code: AI add-on revenue and its effect on gross margin, churn saved by an AI retention feature, break-even pricing for a given inference cost, and (if `ai_inputs` is supplied) support deflection savings. Every input not in the dossier is a labeled illustrative assumption.
2. The agent interprets the tables, proposes opportunities, picks the top 3, recommends AI pricing and packaging, and lists risks.

**Output:** Markdown report with:
1. AI readiness snapshot (data assets, product surface, customer jobs)
2. Opportunity long list (up to 8)
3. Scenario math (computed)
4. Top 3 AI bets
5. AI pricing and packaging (seat plus usage, credits, outcome-based)
6. Risks and what to validate (including unverified market claims)
7. Handoff to Prioritization

**Principles:** Hypotheses, not forecasts. The agent cannot see what competitors or platforms ship today, so any claim about the market, competitors, model capabilities or regulation is labeled unverified and left for the human or the Reviewer to check. It must say when a non-AI fix beats an AI idea. It never invents company facts.

**Focus switch:** `--focus ai` on the Orchestrator adds this stage and tells Prioritization to give AI bets extra attention while still ranking non-AI quick wins.

**Success metrics:** Exec review: "would a Head of Product say this?"; every number traces to the dossier, the computed math or a stated assumption; the Reviewer finds no unlabeled market claims.
