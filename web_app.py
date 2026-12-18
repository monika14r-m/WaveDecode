"""Browser API for the WaveDecode signal-analysis workstation.

The CLI and core DSP modules remain unchanged; this module exposes them to a
small browser interface for synthetic and recorded I/Q analysis.
"""
from __future__ import annotations

import math
import tempfile
from pathlib import Path

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from src.capture.file_capture import load_iq_file
from src.capture.simulator import generate_signal
from src.detection.analyzer import analyze_signal
from src.processing.fft_processor import compute_fft

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"
MAX_UPLOAD_BYTES = 64 * 1024 * 1024
MAX_SAMPLES = 1_000_000
MAX_CHART_POINTS = 1600

app = FastAPI(title="WaveDecode Workstation", docs_url=None, redoc_url=None)
app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")


@app.get("/", response_class=HTMLResponse)
def home():
    return (WEB_DIR / "index.html").read_text(encoding="utf-8")


def _finite(value: float, name: str, minimum: float, maximum: float) -> float:
    value = float(value)
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise HTTPException(422, f"{name} must be between {minimum:g} and {maximum:g}.")
    return value


def _downsample(values: np.ndarray, limit: int = MAX_CHART_POINTS) -> list[float]:
    if values.size <= limit:
        return values.astype(float).tolist()
    indices = np.linspace(0, values.size - 1, limit, dtype=np.int64)
    return values[indices].astype(float).tolist()


def _analyse(samples: np.ndarray, sample_rate: float, source: str, acquisition_mode: str = "FILE ANALYSIS") -> dict:
    if samples.size < 3:
        raise HTTPException(422, "At least three complex I/Q samples are required.")
    if samples.size > MAX_SAMPLES:
        samples = samples[:MAX_SAMPLES]
    report = analyze_signal(samples, sample_rate)
    frequencies, magnitudes = compute_fft(samples, sample_rate)
    spectrum = {
        "frequency_hz": _downsample(frequencies),
        "magnitude_db": _downsample(20 * np.log10(np.maximum(magnitudes, np.finfo(float).tiny))),
    }

    # A compact time-frequency view built from overlapping windows.
    frame_size = min(4096, max(256, 2 ** int(math.floor(math.log2(samples.size)))))
    if samples.size < frame_size:
        frame_size = samples.size
    hop = max(1, frame_size // 2)
    rows = []
    for start in range(0, max(1, samples.size - frame_size + 1), hop):
        frame = samples[start:start + frame_size]
        if frame.size != frame_size:
            continue
        _, frame_mag = compute_fft(frame, sample_rate)
        rows.append(_downsample(20 * np.log10(np.maximum(frame_mag, np.finfo(float).tiny)), 256))
        if len(rows) >= 80:
            break
    return {
        "source": source,
        "acquisition_mode": acquisition_mode,
        "analysis": report,
        "spectrum": spectrum,
        "waterfall": rows,
        "waterfall_frequency_start_hz": -sample_rate / 2,
        "waterfall_frequency_end_hz": sample_rate / 2,
    }


@app.get("/health")
def health():
    return {"status": "ok", "service": "WaveDecode"}


@app.post("/api/analyze/synthetic")
def analyze_synthetic(
    sample_rate: float = Form(2400000),
    duration: float = Form(0.08),
    frequency_a: float = Form(180000),
    frequency_b: float = Form(-420000),
    snr_db: float = Form(18),
):
    sample_rate = _finite(sample_rate, "Sample rate", 1000, 20_000_000)
    duration = _finite(duration, "Duration", 0.001, 1.0)
    frequency_a = _finite(frequency_a, "Tone A", -sample_rate / 2 + 1, sample_rate / 2 - 1)
    frequency_b = _finite(frequency_b, "Tone B", -sample_rate / 2 + 1, sample_rate / 2 - 1)
    snr_db = _finite(snr_db, "SNR", -10, 60)
    if sample_rate * duration > MAX_SAMPLES:
        raise HTTPException(422, f"Synthetic capture is limited to {MAX_SAMPLES:,} samples. Reduce duration or sample rate.")
    samples = generate_signal(
        frequencies=[frequency_a, frequency_b],
        sample_rate=sample_rate,
        duration=duration,
        amplitudes=[1.0, 0.55],
        snr_db=snr_db,
        seed=7,
    )
    return _analyse(samples, sample_rate, "Synthetic signal · reproducible demo", acquisition_mode="SIMULATION")


@app.post("/api/analyze/upload")
async def analyze_upload(
    file: UploadFile = File(...),
    sample_rate: float = Form(...),
    dtype: str = Form("complex64"),
):
    sample_rate = _finite(sample_rate, "Sample rate", 1, 100_000_000)
    if dtype not in {"complex64", "complex128", "int8", "uint8", "float32"}:
        raise HTTPException(422, "Unsupported I/Q dtype.")
    suffix = Path(file.filename or "capture.iq").suffix[:12]
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(prefix="wavedecode-", suffix=suffix, delete=False) as tmp:
            temp_path = Path(tmp.name)
            total = 0
            while chunk := await file.read(1024 * 1024):
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "Upload limit is 64 MB.")
                tmp.write(chunk)
        samples = load_iq_file(temp_path, dtype=dtype, max_samples=MAX_SAMPLES)
        return _analyse(samples, sample_rate, f"Uploaded recording · {file.filename or 'capture.iq'}", acquisition_mode="FILE ANALYSIS")
    except HTTPException:
        raise
    except (ValueError, OSError) as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        await file.close()
        if temp_path:
            temp_path.unlink(missing_ok=True)
