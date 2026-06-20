import json
import os
import traceback

from app.celery_app import celery_app
from app.db import get_sync_session
from app.db_models import AnalysisJob
from app.analysis_service import analyze_audio
from app.downloader import download_audio


@celery_app.task
def run_analysis_job(
    job_id: str,
    audio_path: str,
    options: dict,
    source_url: str | None = None,
) -> None:
    """
    audio_path: pełna ścieżka z rozszerzeniem dla upload;
                ścieżka BEZ rozszerzenia dla URL (yt-dlp dopisuje .wav).
    """
    actual_path = audio_path

    with get_sync_session() as db:
        job = db.get(AnalysisJob, job_id)
        job.status = "processing"
        db.commit()

    try:
        if source_url is not None:
            title = download_audio(source_url, audio_path)
            actual_path = audio_path + ".wav"
            with get_sync_session() as db:
                job = db.get(AnalysisJob, job_id)
                job.title = title
                db.commit()

        result = analyze_audio(actual_path, options)
    except Exception as exc:
        with get_sync_session() as db:
            job = db.get(AnalysisJob, job_id)
            job.status = "failed"
            job.error = f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"
            db.commit()
    else:
        with get_sync_session() as db:
            job = db.get(AnalysisJob, job_id)
            job.status = "done"
            job.result_json = json.dumps(result)
            db.commit()
    finally:
        if os.path.exists(actual_path):
            os.remove(actual_path)
