"""
Contract Risk Analyzer - API
=============================
الاستخدام:
    ollama serve &
    uvicorn api:app --reload
    افتح المتصفح على http://localhost:8000
"""

import json
import shutil
import uuid
from pathlib import Path
from typing import Dict

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from src.graph import build_graph

app = FastAPI(title="Contract Risk Analyzer API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
RED_FLAGS_PATH = str(BASE_DIR / "config" / "red_flags_reference.json")

# مخزن الوظائف في الذاكرة - كافي للـ PoC، مش مناسب لإنتاج حقيقي (هيضيع لو السيرفر اتعمله restart)
# job_id -> {"status", "current", "total", "report_md", "report_json", "error"}
JOBS: Dict[str, dict] = {}


def run_analysis(job_id: str, contract_path: str) -> None:
    """تشتغل في الخلفية - بتحدّث JOBS[job_id] أول بأول أثناء تقدم التحليل."""
    JOBS[job_id]["status"] = "running"
    try:
        agent = build_graph()
        config = {"configurable": {"thread_id": job_id}}

        final_state = None
        for step in agent.stream(
            {"contract_path": contract_path, "red_flags_path": RED_FLAGS_PATH},
            config=config,
            stream_mode="values",
        ):
            final_state = step
            if step.get("clauses"):
                JOBS[job_id]["total"] = len(step["clauses"])
                JOBS[job_id]["current"] = min(step.get("current_index", 0), len(step["clauses"]))

        JOBS[job_id]["status"] = "done"
        JOBS[job_id]["report_md"] = final_state["report_md"]
        JOBS[job_id]["report_json"] = final_state["report_json"]

    except Exception as exc:  # نمسك أي خطأ عشان الواجهة تعرف تعرضه بدل ما الـ job يفضل عالق
        JOBS[job_id]["status"] = "error"
        JOBS[job_id]["error"] = str(exc)


@app.post("/api/analyze")
async def analyze(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    """يستقبل ملف العقد، يبدأ التحليل في الخلفية، ويرجع job_id فورًا."""
    job_id = str(uuid.uuid4())
    extension = Path(file.filename).suffix or ".txt"
    contract_path = UPLOAD_DIR / f"{job_id}{extension}"

    with open(contract_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    JOBS[job_id] = {"status": "pending", "current": 0, "total": 0}
    background_tasks.add_task(run_analysis, job_id, str(contract_path))

    return {"job_id": job_id}


@app.get("/api/status/{job_id}")
async def status(job_id: str):
    """الواجهة بتنادي على الـ endpoint ده كل ثانيتين لحد ما status يبقى done أو error."""
    job = JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job غير موجود")

    response = {
        "status": job["status"],
        "current": job.get("current", 0),
        "total": job.get("total", 0),
    }

    if job["status"] == "done":
        response["report"] = json.loads(job["report_json"])
    if job["status"] == "error":
        response["error"] = job.get("error")

    return response


# لازم يتحط آخر حاجة - بيخلي / يخدم index.html وأي ملفات static تانية
app.mount("/", StaticFiles(directory=str(BASE_DIR / "static"), html=True), name="static")