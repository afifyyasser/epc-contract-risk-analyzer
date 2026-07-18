# Contract Risk Agent (LangGraph)

Agent لتحليل مخاطر عقود EPC، مبني بـ LangGraph بحلقة تصنيف + عقدة تحقق ذاتي.

## البنية
```
contract_risk_agent/
├── run.py                          # نقطة التشغيل
├── requirements.txt
├── config/red_flags_reference.json # "عقل" النظام - قائمة معايير الخطر
├── data/sample_contract.txt        # عقد تجريبي للاختبار
└── src/
    ├── state.py      # تعريف حالة الـ Agent
    ├── prompts.py     # تعليمات التصنيف والتحقق
    ├── nodes.py       # العقد (Nodes): load, split, classify, verify
    ├── graph.py        # تجميع الـ StateGraph والحلقة الشرطية
    └── report.py        # عقدة توليد التقرير
```

## منطق الـ Graph
```
START -> load_contract -> split_clauses -> classify_current_clause
                                                    |
                                                    v
                                            verify_if_red  (فقط لو "أحمر")
                                                    |
                                      لسه فيه بنود؟ (شرطي)
                                    /                        \
                          classify_current_clause      generate_report -> END
                            (رجوع للحلقة)
```

**ليه فيه عقدة تحقق منفصلة؟**
عشان نقلل الإنذارات الكاذبة (False Positives). أي بند يتصنّف "أحمر" من المحلل
الأول بيتراجع عليه "ناقد" مستقل بـ prompt مختلف قبل ما يوصل للإدارة. البنود
الخضراء/الصفراء بتتخطى الخطوة دي توفيرًا للتكلفة والوقت (تقليل عدد استدعاءات
الـ API تقريبًا 70-80% حسب توزيع المخاطر في العقد).

## التشغيل
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY="sk-ant-..."
python run.py data/sample_contract.txt
```

المخرجات: `data/risk_report.md` و `data/risk_report.json`

## نقاط التوسعة الجاهزة في البنية دي (من غير ما تكسر حاجة موجودة)
- **عقد جديدة بسهولة**: عايز تضيف "مقارنة مع عقود سابقة عبر Vector DB"؟
  أضف عقدة `retrieve_similar_clauses` قبل `classify_current_clause` وابعت نتيجتها
  في الـ prompt، من غير ما تلمس باقي الـ Graph.
- **استئناف بعد انقطاع**: الـ Checkpointer (`MemorySaver`) مفعّل بالفعل. لو حبيت
  استمرارية حقيقية عبر جلسات تشغيل مختلفة (مش بس داخل نفس العملية)، بدّل
  `MemorySaver` بـ `SqliteSaver` أو `PostgresSaver`.
- **PDF بدل txt**: عدّل دالة `load_contract` في `src/nodes.py` بس، الباقي
  مايتلمسش.
- **تنسيق ترقيم مختلف عن عقود أرامكو الحقيقية**: عدّل `CLAUSE_PATTERN` في
  `src/nodes.py` ليطابق الشكل الفعلي (Article بدل Clause، ترقيم فرعي أعمق...).

## ملاحظة تم اختبارها فعليًا
تم اختبار منطق الحلقة والتوجيه الشرطي بمحاكاة رد الـ LLM (Mock)، وتأكد أن:
- كل الـ 15 بند في العقد التجريبي تُعالج بدون تكرار أو تفويت.
- فقط البنود المصنّفة "أحمر" تمر على عقدة التحقق الثانية.
التشغيل الفعلي بمفتاح API حقيقي لم يُختبر هنا (لعدم توفر مفتاح)، لكن بنية
الـ Graph نفسها مؤكدة وسليمة.
