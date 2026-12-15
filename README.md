# WaveDecode

**A Python toolkit for complex-baseband I/Q signal analysis**

WaveDecode provides a modular workflow for generating, loading, analysing, and visualising complex-baseband I/Q samples. The current implementation establishes a receive-side signal-analysis foundation using synthetic signals and recorded I/Q files.

> **Scope:** WaveDecode analyses sampled data. It is not a general-purpose protocol decoder and does not transmit RF.

## Capabilities

| Area | Current implementation |
|---|---|
| Signal generation | Reproducible synthetic tones with configurable amplitude, phase, noise, and SNR |
| File input | complex64, complex128, interleaved int8, uint8, and float32 I/Q |
| Spectrum analysis | Windowed FFT with coherent-gain correction and shifted frequency axis |
| Peak detection | Local maxima with configurable noise-aware threshold |
| Signal summary | Dominant peak, estimated SNR, relative noise floor, peak-to-average ratio, approximate occupied bandwidth |
| Visualisation | Spectrum plots and time-frequency waterfall |
| Capture | Optional receive-only RTL-SDR adapter |
| Export | JSON analysis reports and command-line execution |

## Architecture

~~~mermaid
flowchart TD
    A[Synthetic signal] --> C[Capture and input]
    B[Recorded I/Q file] --> C
    D[Optional RTL-SDR input] --> C
    C --> E[Signal processing]
    E --> F[Peak detection and analysis]
    F --> G[JSON report]
    F --> H[Spectrum and waterfall plots]
~~~

The project separates input, processing, detection, export, and visualisation so each stage can be tested independently.

## Repository layout

~~~text
WaveDecode/
├── src/
│   ├── capture/
│   │   ├── file_capture.py
│   │   ├── rtl_sdr_capture.py
│   │   └── simulator.py
│   ├── detection/
│   │   ├── analyzer.py
│   │   └── peak_detector.py
│   ├── export/
│   │   └── result_exporter.py
│   ├── processing/
│   │   └── fft_processor.py
│   ├── visualization/
│   │   ├── spectrum_plot.py
│   │   └── waterfall_plot.py
│   └── main.py
├── tests/
├── requirements.txt
├── requirements-dev.txt
└── README.md
~~~

## Requirements

- Python 3.10 or newer.
- Development dependencies from requirements-dev.txt.
- Optional RTL-SDR hardware, operating-system driver, and pyrtlsdr for receive capture.

## Installation

**Windows PowerShell**

~~~powershell
git clone https://github.com/monika14r-m/WaveDecode.git
cd WaveDecode
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
~~~

**macOS / Linux**

~~~bash
git clone https://github.com/monika14r-m/WaveDecode.git
cd WaveDecode
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
~~~

## Quick start: synthetic signal

~~~bash
python -m src.main
~~~

The default run generates synthetic baseband samples, analyses the spectrum, prints a report, and writes results/analysis.json.

Generate plots:

~~~bash
python -m src.main --plot --waterfall
~~~

Set explicit signal parameters:

~~~bash
python -m src.main --sample-rate 2400000 --duration 0.25 --frequencies 125000 430000 --snr-db 18 --plot-output results/spectrum.png
~~~

## Analyse a recorded I/Q file

~~~bash
python -m src.main --iq-file recordings/capture.iq --dtype complex64 --sample-rate 2400000 --output results/capture-analysis.json
~~~

Raw I/Q files generally do not include metadata. Confirm sample representation, endianness, sample rate, and scaling before analysis.

| Input type | Expected layout |
|---|---|
| complex64 | Native complex float samples |
| complex128 | Native complex double samples |
| int8 | Interleaved signed I/Q bytes |
| uint8 | Interleaved unsigned I/Q bytes, centred at 127.5 |
| float32 | Interleaved float32 I/Q values |

## Optional RTL-SDR receive capture

Install the Python wrapper with pip install pyrtlsdr. Example:

~~~python
from src.capture.rtl_sdr_capture import capture_samples
from src.detection.analyzer import analyze_signal

samples = capture_samples(
    center_frequency=433.92e6,
    sample_rate=2.4e6,
    num_samples=256_000,
    gain="auto",
)

report = analyze_signal(samples, sample_rate=2.4e6)
print(report)
~~~

Hardware, drivers, supported frequency ranges, and gain settings vary by device. This adapter is receive-only. Only monitor signals and frequency bands you are legally permitted to receive.

## Python API example

~~~python
from src.capture.simulator import generate_signal
from src.detection.analyzer import analyze_signal

samples = generate_signal(
    frequencies=[1_000, 2_300],
    sample_rate=10_000,
    duration=1.0,
    amplitudes=[1.0, 0.5],
    snr_db=20,
    seed=7,
)

report = analyze_signal(samples, sample_rate=10_000, min_snr_db=8)
print(report["dominant_frequency"])
print(report["peaks"])
~~~

## Tests

Run pytest -q. Tests cover the core DSP pipeline, input loading, waterfall generation, and report export. Check the repository Actions tab for the latest CI result.

## Interpretation and limitations

- FFT magnitude is a relative spectrum estimate, not a calibrated dBm measurement.
- Accurate RF power measurement requires calibration, impedance knowledge, and gain-chain metadata.
- Peak detection is heuristic; noise, interference, window selection, SNR, and nearby tones affect results.
- The 99% occupied-bandwidth estimate is approximate and based on the analysed FFT frame.
- Single-tone and multi-tone labels describe spectral shape; they do not identify a modulation scheme or protocol.
- The RTL-SDR adapter acquires I/Q samples only. It does not demodulate or decode protocol payloads.
- Raw recordings may contain sensitive location or activity information. Handle and share them carefully.

## Roadmap

1. Add calibration-aware measurements and documented detector benchmarks.
2. Add labelled synthetic datasets for AM, FM, FSK, and PSK feature evaluation.
3. Improve streaming capture and buffer management.
4. Establish reproducible datasets and baselines before introducing ML-based modulation classification.

## Contributing

Focused bug reports, reproducible examples, and pull requests are welcome. Include sample format, sample rate, expected behaviour, and a minimal reproduction.

## License

MIT.


## Browser workstation

WaveDecode also includes a browser-based signal-analysis workstation. It uses the same
Python DSP pipeline as the CLI; the plots and measurements are generated from the
synthetic samples or uploaded recording returned by the analysis API.

Start locally:

~~~bash
uvicorn web_app:app --reload
~~~

Open http://127.0.0.1:8000.

The workstation supports:
- Reproducible two-tone synthetic I/Q with adjustable sample rate, frequencies, duration, and SNR.
- Raw I/Q uploads in complex64, complex128, interleaved int8, uint8, and float32 formats.
- Frequency spectrum, time-frequency waterfall, detected peaks, estimated SNR, and approximate 99% occupied bandwidth.
- Downloadable JSON analysis reports.

Uploads are limited to 64 MB and analysis is capped at 1,000,000 complex samples. The browser service is for analysis, not RF transmission or protocol decoding.

### Deploy

A Render Blueprint is included in `render.yaml`. Connect this repository to Render and create a new Blueprint deployment. The service starts with:

~~~bash
uvicorn web_app:app --host 0.0.0.0 --port $PORT
~~~

The deployment is not live until the hosting provider completes its build and publishes the service URL.
