from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from ..config import BASE_DIR


@dataclass(frozen=True)
class KnowledgeDoc:
    doc_id: str
    title: str
    module: str
    section: str
    content: str


BUILTIN_DOCS: list[KnowledgeDoc] = [
    KnowledgeDoc(
        doc_id="mod_executive",
        title="Executive Dashboard Guide",
        module="executive",
        section="Application Module",
        content=(
            "The Executive Dashboard provides a high-level Q2 vs Q3 2025 comparison across Net Revenue, "
            "Workspace Sign-ups, 30-Day Retention, Paid Conversion Rate, and Net Contribution (Net Revenue minus "
            "Partner Referral Payouts). It includes monthly Gross Billed vs Net Revenue trends, sign-up and "
            "retention dual-axis charts, and a monthly milestone timeline marking when initiatives launched."
        ),
    ),
    KnowledgeDoc(
        doc_id="mod_forensics",
        title="Revenue Forensics Guide",
        module="forensics",
        section="Application Module",
        content=(
            "Revenue Forensics explains why Net Revenue changed from Q2 to Q3 using an additive waterfall bridge: "
            "Q2 Net Revenue + Volume & New Signups + Price, Mix & Discounts + Cancellations Drag + Refunds Delta + "
            "Payment Failures Delta + Unexplained Remainder = Q3 Net Revenue. The Unexplained Remainder is always "
            "shown explicitly (never hidden inside other buckets) to capture price-volume interactions, FX/proration "
            "drift, and mid-cycle billing timing. It also compares September Europe vs Non-Europe shocks."
        ),
    ),
    KnowledgeDoc(
        doc_id="mod_customers",
        title="Customer Intelligence Guide",
        module="customers",
        section="Application Module",
        content=(
            "Customer Intelligence segments performance by Country (US, UK, CA, DE, FR, NL, ES, AU), Subscription Plan "
            "(Starter $29, Pro $79, Business $199), Acquisition Channel (organic, paid_search, outbound, partner_referral), "
            "and recorded Cancellation Reasons (price_increase, low_adoption, competitor, missing_features, payment_failure). "
            "Tables are sortable and show retention, conversion, revenue delta, payouts, and net contribution."
        ),
    ),
    KnowledgeDoc(
        doc_id="mod_initiatives",
        title="Initiative Impact Lab Guide",
        module="initiatives",
        section="Application Module",
        content=(
            "The Initiative Impact Lab evaluates the three company initiatives with formal statistical tests and "
            "computes KEEP, CHANGE, or STOP verdicts dynamically from the active dataset: "
            "(1) New Onboarding Flow uses a randomized controlled trial (RCT) in UK & CA; "
            "(2) European +15% Price Increase uses 2x2 Difference-in-Differences (Europe vs Non-Europe, Jul-Aug Pre vs Sep Post); "
            "(3) Partner Referral Programme compares referred vs non-referred Aug-Sep cohorts on conversion, retention, and payout ROI."
        ),
    ),
    KnowledgeDoc(
        doc_id="mod_simulator",
        title="Scenario Simulator Guide",
        module="simulator",
        section="Application Module",
        content=(
            "The Scenario Simulator lets Analysts and Admins run counterfactual 'what-if' simulations by adjusting "
            "European price change %, EU churn elasticity, partner referral bounty ($), minimum paid tenure gate (days), "
            "onboarding rollout %, and smart dunning payment recovery %. Every projected output is strictly tagged "
            "MODELED ESTIMATE and contrasted against OBSERVED BASELINE actuals—never confused with historical results."
        ),
    ),
    KnowledgeDoc(
        doc_id="mod_evidence",
        title="Evidence & Decisions Guide",
        module="evidence",
        section="Application Module",
        content=(
            "Evidence & Decisions tracks calculation lineage (source tables, SQL/DuckDB/SciPy formulas), the persistent "
            "SQLite Executive Decision Register (PROPOSED, IN_REVIEW, APPROVED, OVERRIDDEN), the system Audit Trail, "
            "and exportable Markdown/JSON executive reports. Analysts propose new decisions (status PROPOSED); "
            "VP Finance / Managers review and approve or mark decisions In Review."
        ),
    ),
    KnowledgeDoc(
        doc_id="mod_admin",
        title="Admin Users & Datasets Guide",
        module="admin",
        section="Application Module",
        content=(
            "The Admin module lets Administrators manage user accounts, assign RBAC roles (Admin, Analyst, VP Finance / Manager), "
            "activate/deactivate accounts, import real CSV or Parquet datasets (workspaces, invoices, optional referral_payouts), "
            "switch active datasets, or restore the synthetic demonstration dataset."
        ),
    ),
    KnowledgeDoc(
        doc_id="metrics_definitions",
        title="Core Financial & Product Metric Definitions",
        module="general",
        section="Metric Definitions",
        content=(
            "Net Revenue = Gross Billed - Refund Amount - Payment Failed Amount + minor settlement/timing drift. "
            "Gross Billed = List Price - Discount Amount. "
            "Net Contribution = Net Revenue - Partner Referral Payouts. "
            "30-Day Retention = share of signed-up workspaces active at day 30 (retained_30d = 1). "
            "Paid Conversion Rate = share of signed-up workspaces converting to a paid plan (converted_paid = 1). "
            "Referral ROI Multiple = Referred Net Revenue / Total Referral Payouts. "
            "Effective Referral CAC per Paid Workspace = Total Referral Payouts / Referred Paid Workspaces."
        ),
    ),
    KnowledgeDoc(
        doc_id="stats_terminology",
        title="Statistical & Causal Inference Terminology",
        module="initiatives",
        section="Statistical Terminology",
        content=(
            "Two-Proportion Z-Test: tests whether two binary rates (e.g., retention or conversion) differ significantly "
            "between treatment and control; p-value < 0.05 indicates statistical significance at the 5% level. "
            "Wilson 95% Confidence Interval: asymmetric interval estimate for proportions that stays well-behaved near 0% or 100%. "
            "Chi-Square Balance Check: verifies whether randomized arms were balanced across countries (UK vs CA). "
            "Difference-in-Differences (DiD): compares Pre-to-Post changes in treated markets (Europe) minus Pre-to-Post "
            "changes in control markets (Non-Europe) using HC1 heteroskedasticity-robust standard errors to control for global trends. "
            "Welch's t-test: compares average revenue per workspace between groups with unequal variances and sample sizes."
        ),
    ),
    KnowledgeDoc(
        doc_id="rbac_workflows",
        title="Workflow & Role-Based Governance FAQ",
        module="general",
        section="Workflow & Security",
        content=(
            "Three RBAC roles govern the platform: Admin (manages users, roles, and CSV/Parquet datasets), "
            "Analyst (views analytics, runs Scenario Simulator, and proposes decisions as PROPOSED), and "
            "VP Finance / Manager (views analytics and approves or marks decisions IN_REVIEW). "
            "The AI Assistant is strictly read-only: it explains metrics, statistical evidence, and decisions, "
            "but never automatically approves, rejects, modifies decisions, or runs arbitrary SQL."
        ),
    ),
]


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


def _load_markdown_file_docs() -> list[KnowledgeDoc]:
    docs: list[KnowledgeDoc] = []
    candidates = [
        ("doc_understanding", "UNDERSTANDING.md", "general"),
        ("doc_decisions", "DECISIONS.md", "evidence"),
        ("doc_data_schema", "data/README.md", "admin"),
    ]
    for prefix, rel_path, module in candidates:
        path = BASE_DIR / rel_path
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        # Split by H2 headings for concise RAG chunks
        sections = re.split(r"\n(?=##\s+)", text)
        for idx, sec in enumerate(sections):
            cleaned = sec.strip()
            if len(cleaned) < 40:
                continue
            first_line = cleaned.splitlines()[0].lstrip("# ").strip()
            docs.append(
                KnowledgeDoc(
                    doc_id=f"{prefix}_{idx}",
                    title=f"{rel_path}: {first_line}",
                    module=module,
                    section="Repository Documentation",
                    content=cleaned[:1200],
                )
            )
    return docs


class KnowledgeBaseRAG:
    def __init__(self) -> None:
        self.docs: list[KnowledgeDoc] = BUILTIN_DOCS + _load_markdown_file_docs()
        self._doc_tokens: list[Counter[str]] = [
            Counter(_tokenize(f"{d.title} {d.module} {d.section} {d.content}"))
            for d in self.docs
        ]
        n_docs = len(self.docs)
        df: Counter[str] = Counter()
        for cnt in self._doc_tokens:
            for tok in cnt.keys():
                df[tok] += 1
        self._idf: dict[str, float] = {
            tok: math.log((1.0 + n_docs) / (1.0 + freq)) + 1.0
            for tok, freq in df.items()
        }

    def retrieve(self, query: str, active_module: str = "executive", top_k: int = 4) -> list[dict]:
        q_tokens = _tokenize(query)
        q_counts = Counter(q_tokens)

        scored: list[tuple[float, KnowledgeDoc]] = []
        for doc, d_counts in zip(self.docs, self._doc_tokens):
            dot = 0.0
            d_norm = 0.0
            q_norm = 0.0
            for tok, cnt in d_counts.items():
                w = cnt * self._idf.get(tok, 1.0)
                d_norm += w * w
                if tok in q_counts:
                    qw = q_counts[tok] * self._idf.get(tok, 1.0)
                    dot += w * qw
            for tok, cnt in q_counts.items():
                qw = cnt * self._idf.get(tok, 1.0)
                q_norm += qw * qw

            sim = dot / (math.sqrt(d_norm) * math.sqrt(q_norm)) if (d_norm > 0 and q_norm > 0) else 0.0
            # Context-aware module boost
            module_boost = 0.18 if doc.module == active_module else (0.05 if doc.module == "general" else 0.0)
            scored.append((sim + module_boost, doc))

        scored.sort(key=lambda item: item[0], reverse=True)
        results = []
        for score, doc in scored[:top_k]:
            results.append(
                {
                    "doc_id": doc.doc_id,
                    "title": doc.title,
                    "module": doc.module,
                    "section": doc.section,
                    "score": round(score, 4),
                    "content": doc.content,
                }
            )
        return results


_RAG_INSTANCE: KnowledgeBaseRAG | None = None


def get_rag_index() -> KnowledgeBaseRAG:
    global _RAG_INSTANCE
    if _RAG_INSTANCE is None:
        _RAG_INSTANCE = KnowledgeBaseRAG()
    return _RAG_INSTANCE
