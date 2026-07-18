"""
Graph Nodes
===========
كل دالة هنا = عقدة (Node) واحدة في الـ LangGraph.
القاعدة الذهبية: كل عقدة بتاخد AgentState وترجع dict فيه بس الحقول اللي اتغيرت.
ده اللي بيخلي كل عقدة قابلة للاختبار بمعزل عن الباقي.
"""

import os
import re
import json

import ollama
import pdfplumber

from src.state import AgentState
from src.prompts import build_classification_prompt, build_verification_prompt

OLLAMA_MODEL = "qwen2.5:7b"  # نفس الموديل الجاهز عند المستخدم محليًا

# نمط قديم: يمسك 'CLAUSE X.Y - العنوان' (عقود بتستخدم الكلمة صراحة)
CLAUSE_PATTERN_WITH_KEYWORD = re.compile(r"(CLAUSE\s+[\d.]+\s*-\s*[^\n]+)", re.IGNORECASE)

# نمط جديد: يمسك 'X.Y العنوان' من غير أي كلمة مفتاحية (شائع في عقود GTC الرسمية)
# لازم يكون العنوان في سطر مستقل (^ ... $ مع MULTILINE) عشان نفرّقه عن نص عادي فيه أرقام
CLAUSE_PATTERN_NUMBERED = re.compile(
    r"^(\d+\.\d+)\s+([A-Z][A-Za-z0-9 ,&/'\-]{2,80})\s*$", re.MULTILINE
)

# سطور جدول المحتويات بتنتهي بنقط متتالية (leader dots) ثم رقم صفحة - نستخدمها للاستبعاد
TOC_LEADER_PATTERN = re.compile(r"\.{4,}\s*\d+\s*$")


def _call_llm_json(system_prompt: str, user_message: str, max_tokens: int = 500) -> dict:
    """استدعاء أولاما محليًا وتحليل الرد كـ JSON."""
    response = ollama.chat(
        model=OLLAMA_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        options={"num_predict": max_tokens},
        format="json",  # يجبر أولاما على إخراج JSON صحيح
    )
    raw_text = response["message"]["content"].strip()
    raw_text = re.sub(r"^```json\s*|\s*```$", "", raw_text)
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        return {"_parse_error": True, "_raw": raw_text}


def _extract_text_from_pdf(path: str) -> str:
    """
    يستخرج النص من كل صفحات الـ PDF ويجمعها في نص واحد متصل.
    لو PDF ممسوح ضوئيًا (صور بدون طبقة نص)، pdfplumber هيرجع نص فاضي
    لهذه الصفحة - في الحالة دي محتاج OCR (خطوة منفصلة غير مضافة هنا).
    """
    pages_text = []
    with pdfplumber.open(path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            if not text.strip():
                print(f"   ⚠️  صفحة {page_number}: لم يُستخرج نص (قد تكون صورة ممسوحة ضوئيًا)")
            pages_text.append(text)
    return "\n".join(pages_text)


# ---------------------------------------------------------------------------
# العقدة 1: تحميل العقد
# ---------------------------------------------------------------------------
def load_contract(state: AgentState) -> dict:
    path = state["contract_path"]

    if path.lower().endswith(".pdf"):
        raw_text = _extract_text_from_pdf(path)
    else:
        with open(path, "r", encoding="utf-8") as f:
            raw_text = f.read()

    return {
        "raw_text": raw_text,
        "contract_name": os.path.basename(path),
    }


# ---------------------------------------------------------------------------
# العقدة 2: تقطيع العقد إلى بنود
# ---------------------------------------------------------------------------
def _strip_toc_lines(text: str) -> str:
    """
    يشيل سطور جدول المحتويات (اللي شكلها 'رقم البند ... عنوان ...... رقم_صفحة').
    بعض عناوين جدول المحتويات بتمتد لسطرين (العنوان طويل)، فالنقط ورقم الصفحة
    بيكونوا في السطر التاني بس. عشان كده، السطر اللي 'قبل مباشرة' سطر بيتشال
    بيتشال هو كمان - خطوة واحدة بس للخلف (مش حلقة متكررة) تجنبًا لحذف فقرات
    حقيقية بالغلط لو حصل تشابه غير مقصود.
    """
    lines = text.split("\n")
    to_remove = [bool(TOC_LEADER_PATTERN.search(line)) for line in lines]

    for i in range(len(lines) - 1):
        if to_remove[i + 1] and not to_remove[i] and lines[i].strip():
            to_remove[i] = True

    cleaned = [line for line, remove in zip(lines, to_remove) if not remove]
    return "\n".join(cleaned)


def _find_clause_headers(text: str) -> list:
    """
    يحاول النمط الأول (CLAUSE X.Y - العنوان) أولاً. لو مالقاش أي تطابق،
    يرجع للنمط الثاني (X.Y العنوان من غير كلمة مفتاحية).
    كل عنصر في الناتج: {"start", "header_end", "clause_id", "clause_title"}
    """
    headers = []

    keyword_matches = list(CLAUSE_PATTERN_WITH_KEYWORD.finditer(text))
    if keyword_matches:
        for match in keyword_matches:
            title_line = match.group(1).strip()
            clause_id_match = re.search(r"CLAUSE\s+([\d.]+)", title_line, re.IGNORECASE)
            clause_id = clause_id_match.group(1) if clause_id_match else None
            headers.append({
                "start": match.start(),
                "header_end": match.end(),
                "clause_id": clause_id,
                "clause_title": title_line,
            })
        return headers

    numbered_matches = list(CLAUSE_PATTERN_NUMBERED.finditer(text))
    for match in numbered_matches:
        clause_id = match.group(1)
        title_text = match.group(2).strip()
        headers.append({
            "start": match.start(),
            "header_end": match.end(),
            "clause_id": clause_id,
            "clause_title": f"{clause_id} {title_text}",
        })
    return headers


def split_clauses(state: AgentState) -> dict:
    text = _strip_toc_lines(state["raw_text"])
    headers = _find_clause_headers(text)

    clauses = []
    for i, header in enumerate(headers):
        body_start = header["header_end"]
        body_end = headers[i + 1]["start"] if i + 1 < len(headers) else len(text)
        body = text[body_start:body_end].strip()

        clauses.append({
            "clause_id": header["clause_id"] or f"unknown-{i}",
            "clause_title": header["clause_title"],
            "clause_text": body,
        })

    if not clauses:
        print(
            "\n⚠️  تحذير: لم يتم استخراج أي بند من هذا الملف.\n"
            "   جُرِّب نمطين للترقيم (CLAUSE X.Y - العنوان) و(X.Y العنوان)\n"
            "   ولم يطابق أيّ منهما. راجع CLAUSE_PATTERN_WITH_KEYWORD و\n"
            "   CLAUSE_PATTERN_NUMBERED في src/nodes.py وعدّلهما ليطابقا\n"
            "   التنسيق الفعلي لهذا الملف.\n"
        )

    return {
        "clauses": clauses,
        "current_index": 0,
        "assessments": [],
    }


# ---------------------------------------------------------------------------
# نماذج محلية زي llama3.2 محدودة السياق - أي بند أطول من كده يتقطع قبل الإرسال
MAX_CLAUSE_CHARS_FOR_LLM = 4000


def _truncate_for_llm(text: str, max_chars: int = MAX_CLAUSE_CHARS_FOR_LLM) -> str:
    if len(text) <= max_chars:
        return text
    return (
        text[:max_chars]
        + "\n\n[...تم اقتطاع باقي نص هذا البند لتجاوزه الحد الأقصى المسموح به لكل استدعاء...]"
    )


# ---------------------------------------------------------------------------
# العقدة 3: تصنيف البند الحالي (تتكرر عبر الحلقة)
# ---------------------------------------------------------------------------
def classify_current_clause(state: AgentState) -> dict:
    idx = state["current_index"]
    clause = state["clauses"][idx]

    system_prompt = build_classification_prompt(state["red_flags_path"])
    truncated_text = _truncate_for_llm(clause["clause_text"])
    user_message = f"البند رقم {clause['clause_id']} - {clause['clause_title']}\n\n{truncated_text}"

    result = _call_llm_json(system_prompt, user_message)

    if result.get("_parse_error"):
        assessment = {
            "clause_id": clause["clause_id"],
            "clause_title": clause["clause_title"],
            "clause_text": clause["clause_text"],
            "risk_level": "yellow",
            "reasoning": f"تعذّر تحليل رد النموذج، يُنصح بمراجعة يدوية. ({result['_raw'][:150]})",
            "financial_impact_estimate": "غير متاح",
            "recommendation": "مراجعة يدوية مطلوبة",
            "verified": False,
            "verification_note": "",
        }
    else:
        assessment = {
            "clause_id": clause["clause_id"],
            "clause_title": clause["clause_title"],
            "clause_text": clause["clause_text"],
            "risk_level": result.get("risk_level", "yellow"),
            "reasoning": result.get("reasoning", ""),
            "financial_impact_estimate": result.get("financial_impact_estimate", ""),
            "recommendation": result.get("recommendation", ""),
            "verified": False,
            "verification_note": "",
        }

    # نضيف التقييم الجديد لقائمة التقييمات المتراكمة
    updated_assessments = state["assessments"] + [assessment]
    return {"assessments": updated_assessments}


# ---------------------------------------------------------------------------
# العقدة 4: التحقق الذاتي — فقط للبنود المصنّفة "أحمر"
# ---------------------------------------------------------------------------
def verify_if_red(state: AgentState) -> dict:
    """
    هذه هي العقدة اللي بتضيف 'ذكاء' حقيقي للنظام: مراجعة نقدية مستقلة
    لأي تصنيف 'أحمر' قبل اعتماده، لتقليل الإنذارات الكاذبة.
    البنود الخضراء/الصفراء بتتخطى هذه الخطوة توفيرًا للتكلفة والوقت.
    """
    last_assessment = state["assessments"][-1]

    if last_assessment["risk_level"] != "red":
        # مفيش داعي للتحقق، بس نعلّمه كمكتمل ونكمل
        updated = state["assessments"][:-1] + [
            {**last_assessment, "verified": True, "verification_note": "لا يتطلب تحقق (ليس أحمر)"}
        ]
        return {"assessments": updated, "current_index": state["current_index"] + 1}

    system_prompt = build_verification_prompt()
    truncated_text = _truncate_for_llm(last_assessment["clause_text"])
    user_message = (
        f"البند: {last_assessment['clause_title']}\n"
        f"نص البند: {truncated_text}\n\n"
        f"تصنيف المحلل الأول: red\n"
        f"سبب التصنيف: {last_assessment['reasoning']}"
    )

    result = _call_llm_json(system_prompt, user_message, max_tokens=300)

    if result.get("_parse_error"):
        final_level = "red"  # نبقي التصنيف كما هو احتياطًا لو التحقق فشل
        note = "تعذّر تشغيل التحقق الثانوي، تم الإبقاء على التصنيف الأصلي احتياطًا."
    else:
        final_level = result.get("final_risk_level", "red")
        note = result.get("verification_note", "")

    updated_last = {
        **last_assessment,
        "risk_level": final_level,
        "verified": True,
        "verification_note": note,
    }
    updated_assessments = state["assessments"][:-1] + [updated_last]

    return {
        "assessments": updated_assessments,
        "current_index": state["current_index"] + 1,
    }


# ---------------------------------------------------------------------------
# منطق التوجيه (Conditional Edge): هل نكمل الحلقة ولا نروح للتقرير؟
# ---------------------------------------------------------------------------
def route_after_verification(state: AgentState) -> str:
    if state["current_index"] < len(state["clauses"]):
        return "classify_next"
    return "generate_report"