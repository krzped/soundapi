from typing import Optional, Literal
from pydantic import BaseModel


class AnalysisOptions(BaseModel):
    bpm: bool = True
    beats: bool = True
    key: bool = True
    chords: bool = True


class AnalysisFromUrlRequest(BaseModel):
    url: str
    start_s: Optional[float] = None
    end_s: Optional[float] = None
    options: AnalysisOptions = AnalysisOptions()


class SilenceBoundaries(BaseModel):
    content_start_s: float
    content_stop_s: float
    content_duration_s: float


class TuningResult(BaseModel):
    frequency_hz: float
    cents_deviation: float


class KeyResult(BaseModel):
    root: str
    mode: Literal["major", "minor"]
    confidence: float


class BpmResult(BaseModel):
    value: float
    confidence: float


class BeatEvent(BaseModel):
    time_s: float
    beat_num: int
    bar_num: int


class ChordEvent(BaseModel):
    time_s: float
    duration_s: float
    root: str
    chord_type: str
    label: str
    confidence: float


class AnalysisResult(BaseModel):
    job_id: str
    status: Literal["pending", "processing", "done", "failed"]
    source_type: Literal["upload", "url"]
    title: Optional[str] = None
    duration_s: Optional[float] = None
    error: Optional[str] = None
    silence: Optional[SilenceBoundaries] = None
    tuning: Optional[TuningResult] = None
    key: Optional[KeyResult] = None
    bpm: Optional[BpmResult] = None
    beats: Optional[list[BeatEvent]] = None
    chords_unique: Optional[list[str]] = None
    chord_timeline: Optional[list[ChordEvent]] = None
