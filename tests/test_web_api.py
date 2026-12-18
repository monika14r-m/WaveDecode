import numpy as np

from src.capture.simulator import generate_signal
from web_app import _analyse


def test_browser_analysis_returns_real_spectrum_and_waterfall():
    sample_rate = 24_000
    samples = generate_signal(
        frequencies=[2_000, -4_000],
        sample_rate=sample_rate,
        duration=0.2,
        snr_db=20,
        seed=7,
    )

    result = _analyse(samples, sample_rate, "test synthetic signal")

    assert result["source"] == "test synthetic signal"
    assert result["analysis"]["sample_count"] == samples.size
    assert len(result["spectrum"]["frequency_hz"]) == len(result["spectrum"]["magnitude_db"])
    assert result["spectrum"]["frequency_hz"]
    assert result["waterfall"]
    assert result["analysis"]["peak_count"] >= 1


def test_browser_chart_payload_is_bounded():
    samples = np.ones(20_000, dtype=np.complex64)
    result = _analyse(samples, 100_000, "bounded payload")

    assert len(result["spectrum"]["frequency_hz"]) <= 1600
    assert all(len(row) <= 256 for row in result["waterfall"])


def test_browser_analysis_distinguishes_simulation_from_file_analysis():
    samples = generate_signal([1_000], sample_rate=8_000, duration=0.05, seed=4)

    simulated = _analyse(
        samples, 8_000, "Synthetic signal · reproducible demo",
        acquisition_mode="SIMULATION",
    )
    recorded = _analyse(
        samples, 8_000, "Uploaded recording · capture.iq",
        acquisition_mode="FILE ANALYSIS",
    )

    assert simulated["acquisition_mode"] == "SIMULATION"
    assert recorded["acquisition_mode"] == "FILE ANALYSIS"
    assert "LIVE RECEIVE" not in {simulated["acquisition_mode"], recorded["acquisition_mode"]}

def test_workstation_renders_acquisition_mode_badge_from_analysis_payload():
    html = __import__("web_app").home()

    assert 'id="modeBadge"' in html
    assert '$("modeBadge").textContent=result.acquisition_mode||"FILE ANALYSIS"' in html
