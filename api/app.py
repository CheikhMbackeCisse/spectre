"""app.py - HTTP layer.

``POST /analyse``      multipart CSV upload -> ``Result`` as JSON.
``GET  /sample/{id}``  ``Result`` for a bundled synthetic demonstration diary.
``POST /ask``          question + serialised Result -> answer (model if a key is set).
``GET  /cohort``       synthetic clinic table, one analysed row per patient.
``/``                  the static page in ``web/``, so one process serves both.

Run from the ``spectre`` directory: ``uvicorn api.app:app``.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles

from contextlib import asynccontextmanager

from api.ask import AskRequest, AskResponse, answer as ask_answer
from api.cohort import CohortModel, get_cohort, warm_in_background
from api.analysis import SAMPLE_IDS, SAMPLES_DIR, analyse_diary_file, sample_result
from api.models import AnalysisModel

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
MAX_UPLOAD_BYTES = 5 * 1024 * 1024

@asynccontextmanager
async def lifespan(_: FastAPI):
    warm_in_background()  # the cohort takes about two minutes to analyse; start now
    yield


app = FastAPI(title="Spectre", lifespan=lifespan)


@app.post("/analyse", response_model=AnalysisModel)
async def post_analyse(file: UploadFile = File(...)) -> AnalysisModel:
    """Analyse an uploaded diary CSV."""
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="file larger than 5 MB")
    fd, name = tempfile.mkstemp(suffix=".csv")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
        label = Path(file.filename or "upload").stem
        return analyse_diary_file(Path(name), label=label, with_start_date=True)
    except Exception as e:  # ingest raises for data-quality problems
        raise HTTPException(status_code=422, detail=str(e)) from e
    finally:
        os.unlink(name)


@app.get("/sample/{sample_id}", response_model=AnalysisModel)
def get_sample(sample_id: str) -> AnalysisModel:
    """Analyse a bundled demonstration diary (synthetic data)."""
    if sample_id not in SAMPLE_IDS:
        raise HTTPException(status_code=404, detail="unknown sample")
    if not (SAMPLES_DIR / f"{sample_id}.csv").is_file():
        raise HTTPException(status_code=404, detail="sample file not bundled")
    return sample_result(sample_id)


@app.get("/cohort", response_model=CohortModel)
def get_cohort_table() -> CohortModel:
    """Synthetic clinic table, sorted by false-alarm probability (ascending).

    Waits for the first build to finish, then answers from memory.
    """
    return get_cohort()


@app.post("/ask", response_model=AskResponse)
def post_ask(req: AskRequest) -> AskResponse:
    """Answer a question about one serialised Result. The raw diary is never accepted."""
    return ask_answer(req)


# Mounted last so the API routes above win.
if WEB_DIR.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
