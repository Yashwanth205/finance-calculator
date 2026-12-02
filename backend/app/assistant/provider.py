from __future__ import annotations

import asyncio
from typing import Any, AsyncIterator

from .. import config


def get_provider_status() -> dict[str, Any]:
    has_key = bool(config.GEMINI_API_KEY)
    use_gemini = config.AI_PROVIDER == "gemini" and has_key
    return {
        "configured_provider": config.AI_PROVIDER,
        "active_mode": "gemini_live" if use_gemini else "grounded_fallback",
        "model": config.GEMINI_MODEL if use_gemini else "local-grounded-rag",
        "gemini_configured": has_key,
    }


def _build_grounded_fallback_text(
    question: str,
    active_module: str,
    live_context: dict[str, Any],
    rag_docs: list[dict],
    current_user: dict,
) -> str:
    """
    Deterministic, strictly grounded response synthesizer used when GEMINI_API_KEY
    is not configured or RI_AI_PROVIDER=local_grounded. Uses ONLY validated live DB
    results and retrieved documentation—never fabricates figures.
    """
    q = question.lower()
    ds = live_context["active_dataset"]
    kpis = live_context["executive_kpis"]
    ds_label = "Synthetic Demonstration Data" if ds.get("is_synthetic") else "Imported Dataset"

    sections: list[str] = []

    if "scenario_simulator_access" in live_context and any(
        w in q for w in ("simulat", "scenario", "what if", "what-if")
    ):
        sections.append(f"**Access Notice:** {live_context['scenario_simulator_access']}")

    if "admin_access_note" in live_context:
        sections.append(f"**Access Notice:** {live_context['admin_access_note']}")

    # 1. Revenue decline / bridge / Q3 net revenue
    if any(w in q for w in ("revenue", "decline", "drop", "fell", "waterfall", "bridge", "unexplained")) or (
        active_module in ("executive", "forensics") and "decision" not in q and "referral" not in q
    ):
        rev = kpis["net_revenue"]
        sections.append(
            f"**Observed Net Revenue ({ds_label} — {ds['name']}):**\n"
            f"- **Q2 Net Revenue:** ${rev['q2']:,.2f}\n"
            f"- **Q3 Net Revenue:** ${rev['q3']:,.2f} (**{rev['delta_pct']:+.2f}%**, ${rev['delta_abs']:+,.2f})"
        )
        if "revenue_forensics" in live_context:
            wf = live_context["revenue_forensics"]["waterfall"]
            fsum = live_context["revenue_forensics"]["summary"]
            drivers = "\n".join(
                f"  - {s['step']}: ${s['amount']:+,.2f} ({s['pct_of_q2']:+.2f}% of Q2)"
                for s in wf
                if s["kind"] not in ("baseline", "total")
            )
            sections.append(
                f"**Revenue Bridge Decomposition (Q2 -> Q3):**\n{drivers}\n"
                f"- **Reconciled:** {fsum['reconciled']} (Explicit Unexplained Remainder: ${fsum['unexplained_remainder']:+,.2f})"
            )

    # 2. Retention & Sign-ups
    if any(w in q for w in ("retention", "30-day", "30 day", "signup", "sign-up", "growth")):
        ret = kpis["retention_30d_pct"]
        sig = kpis["signups"]
        conv = kpis["paid_conversion_pct"]
        sections.append(
            f"**Sign-ups & Retention (Observed):**\n"
            f"- **Workspace Sign-ups:** {sig['q2']:,} (Q2) -> {sig['q3']:,} (Q3) (**{sig['delta_pct']:+.2f}%**)\n"
            f"- **30-Day Retention:** {ret['q2']:.2f}% (Q2) -> {ret['q3']:.2f}% (Q3) (**{ret['delta_pp']:+.2f} pp**)\n"
            f"- **Paid Conversion Rate:** {conv['q2']:.2f}% (Q2) -> {conv['q3']:.2f}% (Q3) (**{conv['delta_pp']:+.2f} pp**)"
        )

    # 3. Initiatives (Onboarding, EU Price Increase, Partner Referral)
    if "initiatives_lab" in live_context and (
        active_module == "initiatives"
        or any(w in q for w in ("europe", "price", "change", "onboarding", "referral", "roi", "payout", "initiative", "keep", "stop"))
    ):
        for init in live_context["initiatives_lab"]:
            key = init["initiative_key"]
            if key == "eu_price_increase" and (
                "europe" in q or "price" in q or "change" in q or active_module == "initiatives" or "decline" in q
            ):
                did = init["did_metrics"]
                c = did["monthly_cancellation_rate"]
                r = did["revenue_comparison"]
                sections.append(
                    f"**European +15% Price Increase — Verdict: {init['recommendation']}**\n"
                    f"- {init['headline']}\n"
                    f"- **Difference-in-Differences (DiD) Evidence:** EU monthly cancellation rate rose from "
                    f"{c['eu_pre_pct']:.2f}% (Jul–Aug) to {c['eu_post_pct']:.2f}% (Sep); DiD = {c['did_pp']:+.2f} pp "
                    f"(95% CI [{c['did_ci_pp'][0]}, {c['did_ci_pp'][1]}] pp, p = {c['p_value']:.4g}).\n"
                    f"- **Revenue & Leakage:** EU Aug->Sep net revenue shifted {r['eu_mom_pct']:+.2f}% vs Non-EU {r['non_eu_mom_pct']:+.2f}%; "
                    f"payment failures DiD = {did['payment_failure_rate']['did_pp']:+.2f} pp (p = {did['payment_failure_rate']['p_value']:.4g}).\n"
                    f"- **Uncertainty:** {init['uncertainty']}"
                )
            elif key == "partner_referral" and (
                "referral" in q or "roi" in q or "payout" in q or "partner" in q or active_module == "initiatives"
            ):
                cm = init["comparison_metrics"]
                ue = cm["unit_economics"]
                pc = cm["paid_conversion"]
                sections.append(
                    f"**Partner Referral Programme — Verdict: {init['recommendation']}**\n"
                    f"- {init['headline']}\n"
                    f"- **Unit Economics:** {cm['referred_signups']:,} referred workspaces, ${ue['total_payouts_usd']:,.2f} payouts, "
                    f"${ue['referred_q3_net_revenue_usd']:,.2f} Q3 net revenue -> Net Contribution **${ue['net_contribution_usd']:+,.2f}** "
                    f"(ROI multiple: **{ue['roi_multiple']}x**, CAC/paid: ${ue['effective_cac_per_paid_usd']:,.2f}).\n"
                    f"- **Paid Conversion:** {pc['referred_pct']:.2f}% (referred) vs {pc['non_referred_pct']:.2f}% (non-referred), "
                    f"p = {pc['p_value']:.4g} (Welch t-test on rev/signup p = {ue['welch_t_p_value']:.4g}).\n"
                    f"- **Uncertainty:** {init['uncertainty']}"
                )
            elif key == "onboarding_flow" and (
                "onboarding" in q or "retention" in q or "experiment" in q or active_module == "initiatives"
            ):
                em = init["experiment_metrics"]
                rt = em["retention_30d"]
                cv = em["paid_conversion"]
                sections.append(
                    f"**New Onboarding Flow — Verdict: {init['recommendation']}**\n"
                    f"- {init['headline']}\n"
                    f"- **RCT Evidence (UK & CA):** 30-day retention rose from {rt['control_pct']:.2f}% to {rt['treatment_pct']:.2f}% "
                    f"({rt['lift_pp']:+.2f} pp, p = {rt['p_value']:.4g}); paid conversion changed {cv['lift_pp']:+.2f} pp (p = {cv['p_value']:.4g}).\n"
                    f"- **Uncertainty:** {init['uncertainty']}"
                )

    # 4. Scenario Simulator
    if "scenario_simulator" in live_context:
        sim = live_context["scenario_simulator"]
        obs = sim["observed_baseline"]
        mod = sim["modeled_outcome"]
        sections.append(
            f"**Scenario Simulator ({sim['result_classification']} — Not Observed Actuals):**\n"
            f"- **Observed Q3 Baseline:** Net Revenue ${obs['q3_net_revenue']:,.2f} | Net Contribution ${obs['q3_net_contribution']:,.2f}\n"
            f"- **Modeled Estimate:** Net Revenue ${mod['q3_net_revenue']:,.2f} ({mod['delta_vs_observed_q3_usd']:+,.2f} vs observed Q3) | "
            f"Net Contribution ${mod['q3_net_contribution']:,.2f} (Est. Gain ${mod['net_contribution_gain_usd']:+,.2f})"
        )

    # 5. Decisions & Audit
    if "evidence_and_decisions" in live_context:
        decs = live_context["evidence_and_decisions"]["decisions"]
        dec_lines = "\n".join(
            f"  - **{d['initiative_name']}**: {d['recommended_action']} — status **{d['decision_status']}** (Owner: {d['owner']})"
            for d in decs[:6]
        )
        sections.append(f"**Current Management Decisions (Read-Only):**\n{dec_lines}")

    # 6. Customer segments
    if "customer_intelligence" in live_context and active_module == "customers":
        top_countries = live_context["customer_intelligence"]["by_country"][:4]
        c_lines = "\n".join(
            f"  - **{c['country']}**: Q3 ${c['net_revenue_q3']:,.2f} ({c['revenue_delta_pct']:+.2f}% vs Q2), Cancel Rate {c['cancellation_rate_pct']:.2f}%"
            for c in top_countries
        )
        sections.append(f"**Top Country Segments (Observed):**\n{c_lines}")

    # 7. Include retrieved RAG doc summary if general or explanatory question
    if rag_docs and (not sections or any(w in q for w in ("how", "what is", "explain", "define", "mean", "module", "help", "term", "test"))):
        top_doc = rag_docs[0]
        sections.append(f"**Documentation Context ({top_doc['title']}):**\n{top_doc['content']}")

    sources = ", ".join(live_context.get("sources_used", []))
    sections.append(
        f"**Sources & Limitations:** Verified against {sources}. "
        f"{'Note: Active dataset is clearly labelled Synthetic Demonstration Data. ' if ds.get('is_synthetic') else ''}"
        f"*(Running in grounded fallback mode because `GEMINI_API_KEY` is not set in the backend environment; "
        f"set `GEMINI_API_KEY` to enable live Gemini {config.GEMINI_MODEL} generation.)*"
    )
    return "\n\n".join(sections)


async def stream_assistant_response(
    system_instruction: str,
    prompt_input: str,
    question: str,
    active_module: str,
    live_context: dict[str, Any],
    rag_docs: list[dict],
    current_user: dict,
) -> AsyncIterator[str]:
    """
    Stream text chunks from Gemini API (when configured) or grounded fallback.
    """
    status = get_provider_status()
    if status["active_mode"] == "gemini_live":
        from google import genai

        client = genai.Client(api_key=config.GEMINI_API_KEY)

        def _sync_stream():
            return client.interactions.create(
                model=config.GEMINI_MODEL,
                system_instruction=system_instruction,
                input=prompt_input,
                generation_config={"max_output_tokens": 1200},
                stream=True,
                store=False,
            )

        # Iterate Gemini sync stream in worker thread via queue so FastAPI async SSE stays non-blocking
        queue: asyncio.Queue[str | Exception | None] = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def _producer():
            try:
                stream = _sync_stream()
                for event in stream:
                    if getattr(event, "event_type", None) == "step.delta":
                        delta = getattr(event, "delta", None)
                        if delta is not None and getattr(delta, "type", None) == "text":
                            text = getattr(delta, "text", "")
                            if text:
                                loop.call_soon_threadsafe(queue.put_nowait, text)
            except Exception as exc:
                loop.call_soon_threadsafe(queue.put_nowait, exc)
            finally:
                loop.call_soon_threadsafe(queue.put_nowait, None)

        producer_task = asyncio.create_task(asyncio.to_thread(_producer))
        try:
            while True:
                item = await queue.get()
                if item is None:
                    break
                if isinstance(item, Exception):
                    raise item
                yield item
        finally:
            await producer_task
        return

    # Grounded fallback mode (streams cleanly in readable chunks)
    text = _build_grounded_fallback_text(
        question=question,
        active_module=active_module,
        live_context=live_context,
        rag_docs=rag_docs,
        current_user=current_user,
    )
    words = text.split(" ")
    chunk_size = 8
    for idx in range(0, len(words), chunk_size):
        piece = " ".join(words[idx : idx + chunk_size])
        if idx + chunk_size < len(words):
            piece += " "
        yield piece
        await asyncio.sleep(0.012)
