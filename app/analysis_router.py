import json
import os
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_client
from app.db import get_db
from app.db_models import AnalysisJob, ApiClient
from app.analysis_models import AnalysisFromUrlRequest, AnalysisOptions, AnalysisResult
from app.analysis_worker import run_analysis_job

TEMP_DIR = os.environ.get("SOUNDAPI_TEMP_DIR", "/tmp/soundapi")
MAX_UPLOAD_MB = int(os.environ.get("SOUNDAPI_MAX_UPLOAD_MB", "50"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024

ALLOWED_MIME_TYPES = {
    "audio/wav", "audio/x-wav", "audio/wave",
    "audio/mpeg", "audio/mp3",
    "audio/flac", "audio/x-flac",
    "audio/ogg",
    "audio/mp4", "audio/x-m4a", "audio/aac", "audio/m4a",
}
ALLOWED_EXTENSIONS = {".wav", ".mp3", ".flac", ".ogg", ".m4a"}

router = APIRouter()


def _is_valid_audio(filename: str | None, content_type: str | None) -> bool:
    if content_type and content_type in ALLOWED_MIME_TYPES:
        return True
    if filename:
        return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS
    return False


def _job_to_result(job: AnalysisJob) -> AnalysisResult:
    data = json.loads(job.result_json) if job.result_json else {}
    return AnalysisResult(
        job_id=job.id,
        status=job.status,
        source_type=job.source_type,
        title=job.title,
        error=job.error,
        **data,
    )


@router.post("/v1/analysis/upload", status_code=202)
async def upload_analysis(
    file: UploadFile = File(...),
    options: str | None = Form(None),
    client: ApiClient = Depends(require_client),
    db: AsyncSession = Depends(get_db),
):
    if not _is_valid_audio(file.filename, file.content_type):
        raise HTTPException(
            status_code=415,
            detail="Unsupported file type. Allowed: mp3, wav, flac, ogg, m4a",
        )

    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"File too large (max {MAX_UPLOAD_MB} MB)")

    parsed_options = AnalysisOptions()
    if options:
        try:
            parsed_options = AnalysisOptions.model_validate_json(options)
        except Exception:
            raise HTTPException(status_code=422, detail="Invalid options JSON")

    job_id = str(uuid.uuid4())
    ext = Path(file.filename).suffix.lower() if file.filename else ".wav"
    audio_path = os.path.join(TEMP_DIR, f"{job_id}{ext}")

    with open(audio_path, "wb") as f:
        f.write(content)

    job = AnalysisJob(
        id=job_id,
        client_id=client.id,
        status="pending",
        source_type="upload",
    )
    db.add(job)
    await db.commit()

    run_analysis_job.delay(job_id, audio_path, parsed_options.model_dump())

    return {"job_id": job_id, "status": "pending"}


@router.post("/v1/analysis/from-url", status_code=202)
async def analyze_from_url(
    request: AnalysisFromUrlRequest,
    client: ApiClient = Depends(require_client),
    db: AsyncSession = Depends(get_db),
):
    if not request.url.startswith(("http://", "https://")):
        raise HTTPException(status_code=422, detail="url must start with http:// or https://")

    job_id = str(uuid.uuid4())
    download_base = os.path.join(TEMP_DIR, job_id)  # bez rozszerzenia — yt-dlp dopisuje .wav

    job = AnalysisJob(
        id=job_id,
        client_id=client.id,
        status="pending",
        source_type="url",
        source_url=request.url,
    )
    db.add(job)
    await db.commit()

    options = request.options.model_dump()
    if request.start_s is not None:
        options["start_s"] = request.start_s
    if request.end_s is not None:
        options["end_s"] = request.end_s

    run_analysis_job.delay(job_id, download_base, options, request.url)

    return {"job_id": job_id, "status": "pending"}


@router.get("/v1/analysis/{job_id}", response_model=AnalysisResult)
async def get_job(
    job_id: str,
    client: ApiClient = Depends(require_client),
    db: AsyncSession = Depends(get_db),
):
    job = await db.get(AnalysisJob, job_id)
    if job is None:
        raise HTTPException(status_code=404)
    if job.client_id != client.id:
        raise HTTPException(status_code=403)
    return _job_to_result(job)


@router.delete("/v1/analysis/{job_id}", status_code=204)
async def delete_job(
    job_id: str,
    client: ApiClient = Depends(require_client),
    db: AsyncSession = Depends(get_db),
):
    job = await db.get(AnalysisJob, job_id)
    if job is None:
        raise HTTPException(status_code=404)
    if job.client_id != client.id:
        raise HTTPException(status_code=403)
    await db.delete(job)
    await db.commit()
