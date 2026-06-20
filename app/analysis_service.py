import essentia.standard as es
import numpy as np

SR = 44100
SILENCE_FRAME_SIZE = 1024
SILENCE_HOP_SIZE = 512


def load_audio(path: str) -> np.ndarray:
    return es.MonoLoader(filename=path, sampleRate=SR)()


def detect_silence_boundaries(audio: np.ndarray) -> dict:
    sss = es.StartStopSilence()
    start_frame, stop_frame = 0, len(audio) // SILENCE_HOP_SIZE
    for frame in es.FrameGenerator(audio, frameSize=SILENCE_FRAME_SIZE, hopSize=SILENCE_HOP_SIZE):
        start_frame, stop_frame = sss(frame)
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
    tuning_hz, tuning_cents = es.TuningFrequencyExtractor()(audio)
    return {
        "frequency_hz": round(float(tuning_hz), 2),
        "cents_deviation": round(float(tuning_cents), 1),
    }


def detect_key(audio: np.ndarray, tuning_hz: float = 440.0) -> dict:
    key, scale, strength = es.KeyExtractor(tuningFrequency=tuning_hz)(audio)
    return {"root": key, "mode": scale, "confidence": round(float(strength), 3)}


def detect_bpm_and_beats(audio: np.ndarray) -> tuple[dict, list]:
    bpm, beats, confidence, _, _ = es.RhythmExtractor2013(method="multifeature")(audio)
    beat_events = [
        {"time_s": round(float(t), 3), "beat_num": (i % 4) + 1, "bar_num": (i // 4) + 1}
        for i, t in enumerate(beats)
    ]
    return (
        {"value": round(float(bpm), 2), "confidence": round(float(confidence), 3)},
        beat_events,
    )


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
    chord_labels, chord_strengths = es.ChordsDetectionBeats()(np.array(hpcps), beats_arr)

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

    # optional time range — from-url with start_s / end_s
    start_s = options.get("start_s")
    end_s = options.get("end_s")
    if start_s is not None or end_s is not None:
        start_sample = int((start_s or 0.0) * SR)
        end_sample = int(end_s * SR) if end_s is not None else len(audio)
        audio = audio[start_sample:end_sample]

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
        bpm, beats = detect_bpm_and_beats(trimmed)
        if options.get("bpm"):
            result["bpm"] = bpm
        if options.get("beats"):
            result["beats"] = beats

    if options.get("chords"):
        beat_times = [b["time_s"] for b in beats]
        chord_timeline = detect_chords(trimmed, beat_times)
        result["chords_unique"] = sorted(set(e["label"] for e in chord_timeline))
        result["chord_timeline"] = chord_timeline

    return result
