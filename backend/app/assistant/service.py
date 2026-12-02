from __future__ import annotations

import json
from typing import Any

from .. import config
from ..models import AssistantChatRequest
from .db_tools import get_controlled_live_context
from .knowledge_base import get_rag_index
from .provider import get_provider_status, stream_assistant_response


MODULE_SUGGESTED_QUESTIONS = {
    "executive": [
        "What is our current Q3 net revenue compared to Q2?",
        "Why did revenue decline despite +22% sign-up growth?",
        "What happened to our 30-day retention and paid conversion?",
    ],
    "forensics": [
        "Break down the Q2 to Q3 revenue waterfall bridge.",
        "What is the Unexplained Remainder and why is it tracked separately?",
        "How did September payment failures and refunds affect Europe?",
    ],
    "customers": [
        "Which countries and subscription plans drove the Q3 contraction?",
        "Compare acquisition channels by net contribution after payouts.",
        "What are the top recorded cancellation reasons in Q3?",
    ],
    "initiatives": [
        "Why is the European pricing strategy marked CHANGE?",
        "Explain the partner referral programme's ROI and statistical tests.",
        "Did the new onboarding flow cause a statistically significant retention lift?",
    ],
    "simulator": [
        "Explain the difference between modeled estimates and observed baseline here.",
        "How does changing EU price adjustment and smart dunning affect Q3 net contribution?",
        "Why does setting referral minimum paid tenure to 60 days improve ROI?",
    ],
    "evidence": [
        "What are the current management decisions and their statuses?",
        "Who approved or updated recent decisions in the audit trail?",
        "How are the revenue bridge and DiD calculations traced to source tables?",
    ],
    "admin": [
        "What permissions separate Admin, Analyst, and VP Finance roles?",
        "Which CSV or Parquet files are required to import real company data?",
        "How many users and datasets are currently active in SQLite?",
    ],
}


def build_assistant_turn(
    payload: AssistantChatRequest,
    current_user: dict,
) -> tuple[dict[str, Any], str, str, dict[str, Any], list[dict]]:
    rag = get_rag_index()
    rag_docs = rag.retrieve(payload.message, active_module=payload.active_module, top_k=4)

    live_context = get_controlled_live_context(
        current_user=current_user,
        active_module=payload.active_module,
        query=payload.message,
        scenario_params=payload.scenario_params,
    )

    provider_info = get_provider_status()
    ds_meta = live_context["active_dataset"]

    system_instruction = (
        "You are the 'Revenue Intelligence AI Assistant', an executive SaaS analytics and decision-support advisor.\n"
        "STRICT RULES:\n"
        "1. Use ONLY the verified live data and retrieved documentation provided in the context. Never invent financial figures, p-values, confidence intervals, or audit events.\n"
        "2. If a number or capability is unavailable or restricted by the user's RBAC role, state that clearly.\n"
        "3. Clearly distinguish OBSERVED data from MODELED ESTIMATES (Scenario Simulator).\n"
        "4. If the active dataset has is_synthetic=true, explicitly note that figures come from the Synthetic Demonstration Dataset.\n"
        "5. Explain statistical terms (p-value, 95% Wilson CI, Difference-in-Differences, Welch t-test) in simple, accessible language.\n"
        "6. Cite supporting metrics, assumptions, and uncertainty/limitations.\n"
        "7. You are strictly READ-ONLY: never claim to approve, reject, modify, or execute SQL/decisions.\n"
        f"Active User: {current_user['full_name']} | Role: {current_user['role_label']}\n"
        f"Active Module: {payload.active_module}"
    )

    history_slice = payload.history[-config.CHAT_MAX_HISTORY_TURNS :]
    history_text = "\n".join(
        f"{m.role.upper()}: {m.content}" for m in history_slice
    )

    rag_text = "\n\n".join(
        f"[{d['doc_id']}] {d['title']} ({d['section']}):\n{d['content']}"
        for d in rag_docs
    )

    prompt_input = (
        f"=== RETRIEVED APPLICATION DOCUMENTATION (RAG) ===\n{rag_text}\n\n"
        f"=== VALIDATED LIVE DATABASE & ANALYTICS CONTEXT ===\n{json.dumps(live_context, default=str)}\n\n"
        f"=== RECENT CONVERSATION HISTORY ===\n{history_text or '(none)'}\n\n"
        f"=== USER QUESTION (Active Module: {payload.active_module}) ===\n{payload.message}"
    )

    meta = {
        "active_module": payload.active_module,
        "provider_mode": provider_info["active_mode"],
        "model": provider_info["model"],
        "gemini_configured": provider_info["gemini_configured"],
        "dataset_name": ds_meta.get("name"),
        "dataset_is_synthetic": ds_meta.get("is_synthetic", True),
        "sources_used": live_context.get("sources_used", []),
        "rag_docs": [{"doc_id": d["doc_id"], "title": d["title"], "score": d["score"]} for d in rag_docs],
    }
    return meta, system_instruction, prompt_input, live_context, rag_docs
