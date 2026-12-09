# BearingScope

BearingScope is an offline, browser-based rolling-bearing fault-diagnosis demo. Python's standard library serves the page and performs analysis; the frontend uses only HTML, CSS, and vanilla JavaScript.

## Run

```sh
python3 app.py
```

Open <http://localhost:8000>. Upload a CSV or select a built-in synthetic sample, set speed and fault multipliers, then choose **Analyze signal**. CSVs may contain one signal column or time and signal columns; a sampling rate is inferred from time spacing, or defaults to 12 kHz. No data leaves the machine.

## Features

- CSV parsing with header skipping and comma/semicolon delimiters.
- Canvas waveform with min, max, and RMS; GAF heatmap toggle for GADF/GASF.
- Envelope-spectrum fault heuristic, class scores, characteristic frequencies, confidence, and leading peaks.
- Four deterministic, one-second sample signals at 12 kHz.

## Method notes

GAF input is the first 1024 samples, padded with the last sample or truncated as needed. Min-max scaling maps values into [-1, 1], then `phi = arccos(x)`. GADF is `sin(phi_i - phi_j)` and GASF is `cos(phi_i + phi_j)`. Heatmap display uses mean-pooled angular bins (up to 160×160).

The backend computes a Hilbert analytic signal through FFT frequency-bin doubling, takes its magnitude envelope, then computes the envelope spectrum. For each characteristic frequency (shaft Hz times BPFO/BPFI/BSF multiplier), it sums the peak-to-median-background magnitude ratio for the first five harmonics, weighted by 1/h. The surrounding background band spans +/-15% around each target, excluding its central +/-2.5% band. Scores are shown as these ratios. A fault is selected only when the leading total exceeds a threshold; confidence reflects its margin over both the runner-up and threshold. This is a transparent demo heuristic, not a trained model or validated maintenance instrument; speed, sensor placement, resonance, noise, and nonstationary operation affect its output.

## Sample data

Normal is broadband noise plus shaft harmonics. Outer-race impacts repeat at BPFO; inner-race impacts repeat at BPFI and are amplitude-modulated at shaft rate; ball impacts repeat at twice BSF. Fault impacts excite a decaying 2.4 kHz resonance, with added broadband noise. Samples are deterministic for reproducibility.

## Tests

```sh
python3 -m unittest discover -s tests
```

## Screenshots

- `[Screenshot: input and sample selection]`
- `[Screenshot: waveform, GAF, and diagnosis results]`
