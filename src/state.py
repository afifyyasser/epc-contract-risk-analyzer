"""
State Definition
=================
الحالة (State) هي "ذاكرة" الـ Agent المشتركة بين كل العقد (Nodes).
كل عقدة بتاخد الحالة، تعدّل جزء منها، وترجعها للـ Graph عشان يقرر العقدة الجاية.
"""

from typing import TypedDict, List, Literal


class ClauseAssessment(TypedDict):
    """نتيجة تحليل بند واحد من العقد."""
    clause_id: str
    clause_title: str
    clause_text: str
    risk_level: Literal["green", "yellow", "red"]
    reasoning: str
    financial_impact_estimate: str
    recommendation: str
    verified: bool          # هل مرّ على خطوة التحقق الثانية؟
    verification_note: str  # ملاحظة التحقق (فارغة لو مفيش تحقق حصل)


class AgentState(TypedDict):
    """الحالة الكاملة للـ Agent طوال دورة حياة تحليل عقد واحد."""

    # مدخلات ثابتة (تُحدَّد مرة واحدة عند البداية)
    contract_path: str
    red_flags_path: str

    # تُملأ أثناء التنفيذ
    contract_name: str
    raw_text: str
    clauses: List[dict]          # البنود الخام بعد التقطيع
    current_index: int           # مؤشر البند الحالي (لدعم الحلقة/الاستئناف)
    assessments: List[ClauseAssessment]

    # المخرج النهائي
    report_md: str
    report_json: str