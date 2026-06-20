from typing import Optional, Literal
from pydantic import BaseModel, Field, model_validator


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

    @model_validator(mode="after")
    def validate_time_range(self) -> "AnalysisFromUrlRequest":
        if self.start_s == 0:
            self.start_s = None
        if self.end_s == 0:
            self.end_s = None
        start = self.start_s or 0.0
        if self.end_s is not None and self.end_s <= start:
            raise ValueError("end_s must be greater than start_s")
        return self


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


class BpmEngineResult(BaseModel):
    value: float
    confidence: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )


class BpmResult(BaseModel):
    essentia: BpmEngineResult
    madmom: Optional[BpmEngineResult] = None
    octave_disagreement: Optional[bool] = Field(
        default=None,
        description=(
            "True when essentia and madmom estimates differ by ~2× (octave error). "
            "madmom estimate is typically correct in that case."
        ),
    )


class BeatEvent(BaseModel):
    time_s: float


class DownbeatEvent(BaseModel):
    time_s: float
    beat_num: int


class MeterResult(BaseModel):
    beats_per_bar: int


class DownbeatsResult(BaseModel):
    beats: list[DownbeatEvent]
    meter: MeterResult


class ChordEvent(BaseModel):
    time_s: float
    duration_s: float
    root: str
    chord_type: str
    label: str
    confidence: float


class ChordEventMadmom(BaseModel):
    time_s: float
    end_s: float
    duration_s: float
    label: str
    root: str
    chord_type: str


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
    downbeats: Optional[DownbeatsResult] = None
    bpm_intervals: Optional[list[float]] = Field(
        default=None,
        description="Local BPM for each inter-beat interval as returned by RhythmExtractor2013. "
                    "Length is len(beats)-1.",
    )
    bpm_interpolated: Optional[list[float]] = Field(
        default=None,
        description="Local BPM computed directly from consecutive beat timestamps: "
                    "60 / (beats[i+1].time_s - beats[i].time_s). Length is len(beats)-1.",
    )
    chords_unique: Optional[list[str]] = None
    chord_timeline: Optional[list[ChordEvent]] = None
    chords_unique_madmom: Optional[list[str]] = None
    chord_timeline_madmom: Optional[list[ChordEventMadmom]] = None
