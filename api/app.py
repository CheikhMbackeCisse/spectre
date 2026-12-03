"""app.py - HTTP layer.

``POST /analyse``      multipart CSV upload -> ``Result`` as JSON.
``GET  /sample/{id}``  ``Result`` for a bundled synthetic demonstration diary.

Run from the ``spectre`` directory: ``uvicorn api.app:app``.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile

from api.models import ResultModel, result_to_model
from engine.pipeline import analyse

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "data" / "samples"
SAMPLE_IDS = ("false_weekly", "injected_26d", "no_cycle")
MAX_UPLOAD_BYTES = 5 * 1024 * 1024

app = FastAPI(title="Spectre")


def _run(path: Path) -> ResultModel:
    try:
        return result_to_model(analyse(path))
    except HTTPException:
        raise
    except Exception as e:  # ingest raises for data-quality problems
        raise HTTPException(status_code=422, detail=str(e)) from e


@app.post("/analyse", response_model=ResultModel)
async def post_analyse(file: UploadFile = File(...)) -> ResultModel:
    """Analyse an uploaded diary CSV."""
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="file larger than 5 MB")
    fd, name = tempfile.mkstemp(suffix=".csv")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
        return _run(Path(name))
    finally:
        os.unlink(name)


@app.get("/sample/{sample_id}", response_model=ResultModel)
def get_sample(sample_id: str) -> ResultModel:
    """Analyse a bundled demonstration diary (synthetic data)."""
    if sample_id not in SAMPLE_IDS:
        raise HTTPException(status_code=404, detail="unknown sample")
    path = SAMPLES_DIR / f"{sample_id}.csv"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="sample file not bundled")
    return _run(path)
