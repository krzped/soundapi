import essentia.standard as es
import math
import numpy as np

try:
    # madmom 0.16.1 uses collections.Callable etc., removed in Python 3.10+
    import collections
    import collections.abc
    for _name in dir(collections.abc):
        if not hasattr(collections, _name):
            setattr(collections, _name, getattr(collections.abc, _name))

    # madmom uses pkg_resources which may be absent in Python 3.12 slim images;
    # provide a minimal stub that satisfies get_distribution() and resource_filename()
    import sys as _sys
    if 'pkg_resources' not in _sys.modules:
        import types as _types
        import importlib.metadata as _imeta
        import os as _os
        _pr = _types.ModuleType('pkg_resources')
        class _Dist:
            def __init__(self, n):
                try: self.version = _imeta.version(n)
                except Exception: self.version = '0.0.0'
        _pr.get_distribution = lambda n: _Dist(n)
        def _res_fn(pkg, res):
            base = pkg.split('.')[0]
            mod = _sys.modules.get(base)
            if mod is None:
                import importlib as _il
                mod = _il.import_module(base)
            return _os.path.join(_os.path.dirname(mod.__file__), res)
        _pr.resource_filename = _res_fn
        _pr.require = lambda *a, **k: None
        _sys.modules['pkg_resources'] = _pr

    # madmom 0.16.1 uses np.float/np.int removed in NumPy 1.24; patch without
    # triggering DeprecationWarning from hasattr on already-deprecated aliases
    import numpy as _np
    import warnings as _w
    for _alias, _builtin in (('float', float), ('int', int), ('complex', complex)):
        with _w.catch_warnings():
            _w.simplefilter('ignore')
            if not hasattr(_np, _alias):
                setattr(_np, _alias, _builtin)

    from madmom.features.beats import RNNBeatProcessor, DBNBeatTrackingProcessor
    from madmom.features.downbeats import RNNDownBeatProcessor, DBNDownBeatTrackingProcessor
    from madmom.features.chords import CNNChordFeatureProcessor, CRFChordRecognitionProcessor
    _beat_rnn = RNNBeatProcessor()
    _beat_dbn = DBNBeatTrackingProcessor(fps=100)
    _downbeat_rnn = RNNDownBeatProcessor()
    _downbeat_dbn = DBNDownBeatTrackingProcessor(beats_per_bar=4, fps=100)
    _chord_cnn = CNNChordFeatureProcessor()
    _chord_crf = CRFChordRecognitionProcessor(fps=10)
    _MADMOM_AVAILABLE = True
    print("[soundapi] madmom loaded OK", flush=True)
except Exception as _e:
    _MADMOM_AVAILABLE = False
    print(f"[soundapi] madmom unavailable: {_e}", flush=True)

SR = 44100
SILENCE_FRAME_SIZE = 1024
SILENCE_HOP_SIZE = 512


def load_audio(path: str) -> np.ndarray:
    return es.MonoLoader(filename=path, sampleRate=SR)()


def detect_silence_boundaries(audio: np.ndarray) -> dict:
    sss = es.StartStopSilence()
    start_frame, stop_frame = 0, len(audio) // SILENCE_HOP_SIZE
    for frame in es.FrameGenerator(audio, frameSize=SILENCE_FRAME_SIZE, hopSize=SILENCE_HOP_SIZE):
        start_frame, stop_frame, *_ = sss(frame)
    start_s = round(start_frame * SILENCE_HOP_SIZE / SR, 3)
    stop_s = round(stop_frame * SILENCE_HOP_SIZE / SR, 3)
    return {
        "content_start_s": start_s,
        "content_stop_s": stop_s,
        "content_duration_s": round(stop_s - start_s, 3),
    }


def trim_audio(audio: np.ndarray, silence: dict) -> np.ndarray:
    start = int(silence["content_start_s"] * SR)
    stop = int(silence["content_stop_s"] * SR)
    return audio[start:stop]


def detect_tuning(audio: np.ndarray) -> dict:
    tuning_hz, *_ = es.TuningFrequencyExtractor()(audio)
    tuning_hz = float(tuning_hz)
    # Second output of TuningFrequencyExtractor is not cents — calculate deviation
    # analytically: 1200 * log2(f / 440) gives exact cents from A440 standard.
    cents = round(1200.0 * math.log2(tuning_hz / 440.0), 1)
    return {
        "frequency_hz": round(tuning_hz, 2),
        "cents_deviation": cents,
    }


def detect_key(audio: np.ndarray, tuning_hz: float = 440.0) -> dict:
    key, scale, strength = es.KeyExtractor(tuningFrequency=tuning_hz)(audio)
    return {"root": key, "mode": scale, "confidence": round(float(strength), 3)}


_RHYTHM_CONFIDENCE_MAX = 5.32  # empirical max for RhythmExtractor2013 multifeature
_OCTAVE_RATIO_LO = 1.85
_OCTAVE_RATIO_HI = 2.15


def _is_octave_disagreement(a: float, b: float) -> bool:
    ratio = max(a, b) / min(a, b)
    return _OCTAVE_RATIO_LO <= ratio <= _OCTAVE_RATIO_HI


def detect_bpm_and_beats(audio: np.ndarray) -> tuple[dict, list, list]:
    bpm, beats, confidence, _, bpm_intervals = es.RhythmExtractor2013(method="multifeature")(audio)
    # Raw confidence is on a ~0–5.32 scale (number of agreeing sub-trackers),
    # not [0, 1]. Normalize so API consumers get a standard probability-like value.
    normalized = round(min(float(confidence) / _RHYTHM_CONFIDENCE_MAX, 1.0), 3)
    beat_events = [{"time_s": round(float(t), 3)} for t in beats]
    local_bpms = [round(60.0 / float(iv), 2) for iv in bpm_intervals if float(iv) > 0]
    return (
        {"value": round(float(bpm), 2), "confidence": normalized},
        beat_events,
        local_bpms,
    )


def detect_bpm_madmom(audio_path: str) -> dict | None:
    if not _MADMOM_AVAILABLE:
        return None
    try:
        act = _beat_rnn(audio_path)
        beats = _beat_dbn(act)
        if len(beats) < 2:
            return None
        bpm = round(float(60.0 / float(np.diff(beats).mean())), 2)
        return {"value": bpm}
    except Exception as e:
        print(f"[soundapi] madmom detection error: {e}", flush=True)
        return None


def detect_downbeats_and_meter(audio_path: str) -> dict | None:
    if not _MADMOM_AVAILABLE:
        return None
    try:
        act = _downbeat_rnn(audio_path)

        # madmom creates ragged numpy arrays internally, which numpy>=1.24 rejects.
        # Patch both np.array and np.asarray to fall back to dtype=object for ragged input.
        _orig_array = np.array
        _orig_asarray = np.asarray
        def _compat_array(obj, *args, **kwargs):
            try:
                return _orig_array(obj, *args, **kwargs)
            except ValueError as _ve:
                if "inhomogeneous" in str(_ve):
                    kwargs.setdefault("dtype", object)
                    return _orig_array(obj, *args, **kwargs)
                raise
        def _compat_asarray(obj, *args, **kwargs):
            try:
                return _orig_asarray(obj, *args, **kwargs)
            except ValueError as _ve:
                if "inhomogeneous" in str(_ve):
                    kwargs.setdefault("dtype", object)
                    return _orig_asarray(obj, *args, **kwargs)
                raise
        np.array = _compat_array
        np.asarray = _compat_asarray
        try:
            raw = _downbeat_dbn(act)
        finally:
            np.array = _orig_array
            np.asarray = _orig_asarray

        if len(raw) < 2:
            return None
        beat_events = []
        beat_nums = []
        for row in raw:
            beat_events.append({"time_s": round(float(row[0]), 3), "beat_num": int(row[1])})
            beat_nums.append(int(row[1]))
        beats_per_bar = max(beat_nums)
        return {
            "beats": beat_events,
            "meter": {"beats_per_bar": beats_per_bar},
        }
    except Exception as e:
        import traceback as _tb
        print(f"[soundapi] madmom downbeat error: {e}\n{_tb.format_exc()}", flush=True)
        return None


def detect_chords_madmom(audio_path: str, content_s: float) -> dict | None:
    if not _MADMOM_AVAILABLE:
        return None
    try:
        features = _chord_cnn(audio_path)
        chords = _chord_crf(features)
        min_duration = content_s * 0.02
        totals: dict[str, float] = {}
        events = []
        for item in chords:
            start = float(item[0])
            end = float(item[1])
            label = str(item[2])
            if label in ("N", "X", ""):
                continue
            duration = round(end - start, 3)
            parts = label.split(":")
            root = parts[0]
            chord_type = parts[1] if len(parts) > 1 else "maj"
            events.append({
                "time_s": round(start, 3),
                "end_s": round(end, 3),
                "duration_s": duration,
                "label": label,
                "root": root,
                "chord_type": chord_type,
            })
            totals[label] = totals.get(label, 0.0) + duration
        unique = sorted(k for k, v in totals.items() if v >= min_duration)
        return {"timeline": events, "unique": unique}
    except Exception as e:
        print(f"[soundapi] madmom chord error: {e}", flush=True)
        return None


def detect_chords(audio: np.ndarray, beats: list) -> list:
    windowing = es.Windowing(type="blackmanharris62")
    spectrum = es.Spectrum()
    spec_peaks = es.SpectralPeaks(
        orderBy="magnitude", magnitudeThreshold=1e-5,
        minFrequency=40, maxFrequency=5000, maxPeaks=10000,
    )
    hpcp_algo = es.HPCP()

    hpcps = [
        hpcp_algo(*spec_peaks(spectrum(windowing(frame))))
        for frame in es.FrameGenerator(audio, frameSize=4096, hopSize=1024)
    ]

    beats_arr = np.array(beats, dtype="float32")
    chord_labels, chord_strengths, *_ = es.ChordsDetectionBeats()(np.array(hpcps), beats_arr)

    events = []
    for i, (label, strength) in enumerate(zip(chord_labels, chord_strengths)):
        if label in ("N", "X"):
            continue
        time_s = float(beats_arr[i])
        next_time = float(beats_arr[i + 1]) if i + 1 < len(beats_arr) else time_s + 2.0
        parts = label.split(":")
        events.append({
            "time_s":     round(time_s, 3),
            "duration_s": round(next_time - time_s, 3),
            "root":       parts[0],
            "chord_type": parts[1] if len(parts) > 1 else "maj",
            "label":      label,
            "confidence": round(float(strength), 3),
        })
    return events


def analyze_audio(audio_path: str, options: dict) -> dict:
    audio = load_audio(audio_path)

    start_s = options.get("start_s") or 0.0
    end_s = options.get("end_s")
    if start_s > 0 or (end_s is not None and end_s > 0):
        start_sample = int(start_s * SR)
        end_sample = int(end_s * SR) if end_s else len(audio)
        audio = audio[start_sample:end_sample]
        if len(audio) == 0:
            raise ValueError(f"Time range {start_s}s–{end_s}s yields empty audio")

    duration = float(es.Duration()(audio))

    silence = detect_silence_boundaries(audio)
    trimmed = trim_audio(audio, silence)
    tuning = detect_tuning(trimmed)

    result: dict = {
        "duration_s": round(duration, 2),
        "silence": silence,
        "tuning": tuning,
    }

    if options.get("key"):
        result["key"] = detect_key(trimmed, tuning_hz=tuning["frequency_hz"])

    if options.get("bpm") or options.get("beats") or options.get("chords"):
        bpm_essentia, beats, local_bpms = detect_bpm_and_beats(trimmed)
        if options.get("bpm"):
            bpm_out: dict = {"essentia": bpm_essentia}
            madmom_out = detect_bpm_madmom(audio_path)
            if madmom_out is not None:
                bpm_out["madmom"] = madmom_out
                bpm_out["octave_disagreement"] = _is_octave_disagreement(
                    bpm_essentia["value"], madmom_out["value"]
                )
            result["bpm"] = bpm_out
        if options.get("beats"):
            result["beats"] = beats
            result["bpm_intervals"] = local_bpms
            times = [b["time_s"] for b in beats]
            result["bpm_interpolated"] = [
                round(60.0 / (times[i + 1] - times[i]), 2)
                for i in range(len(times) - 1)
                if times[i + 1] - times[i] > 0
            ]
            downbeats_out = detect_downbeats_and_meter(audio_path)
            if downbeats_out is not None:
                result["downbeats"] = downbeats_out

    if options.get("chords"):
        beat_times = [b["time_s"] for b in beats]
        chord_timeline = detect_chords(trimmed, beat_times)

        content_s = silence["content_duration_s"] or (duration + 1)
        min_duration = content_s * 0.02
        totals: dict[str, float] = {}
        for e in chord_timeline:
            totals[e["label"]] = totals.get(e["label"], 0.0) + e["duration_s"]
        result["chords_unique"] = sorted(k for k, v in totals.items() if v >= min_duration)
        result["chord_timeline"] = chord_timeline

        madmom_chords = detect_chords_madmom(audio_path, content_s)
        if madmom_chords is not None:
            result["chord_timeline_madmom"] = madmom_chords["timeline"]
            result["chords_unique_madmom"] = madmom_chords["unique"]

    return result
