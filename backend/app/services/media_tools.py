"""FFmpeg helpers: inspect a media file and measure its waveform, tempo and loudness."""

import asyncio
import json
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ANALYSIS_RATE = 11025
WAVEFORM_POINTS = 800
HOP = 128


@dataclass
class MediaInfo:
    duration: float
    has_video: bool


@dataclass
class Analysis:
    bpm: float | None
    loudness_lufs: float | None
    waveform: list[float]


async def _run(*args: str) -> tuple[bytes, str]:
    process = await asyncio.create_subprocess_exec(
        *args, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    try:
        out, err = await process.communicate()
    except asyncio.CancelledError:
        process.kill()
        raise
    text = err.decode(errors="replace")
    if process.returncode != 0:
        lines = text.strip().splitlines()
        raise RuntimeError(lines[-1] if lines else f"{args[0]} failed")
    return out, text


async def probe(path: Path) -> MediaInfo:
    out, _ = await _run(
        "ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json", str(path)
    )
    data = json.loads(out)
    kinds = {s.get("codec_type") for s in data.get("streams", [])}
    if "audio" not in kinds:
        raise RuntimeError("This video has no sound.")
    return MediaInfo(duration=float(data["format"]["duration"]), has_video="video" in kinds)


# What an added file may really be, whatever its name says. Playlist formats are left out on
# purpose: they can make FFmpeg open other files or web addresses.
ADDED_FORMATS = "mov,mp4,m4a,3gp,3g2,mj2,mp3,wav,w64,flac,ogg,aac,matroska,webm"
SAFE_INPUT = ("-protocol_whitelist", "file", "-format_whitelist", ADDED_FORMATS)


async def prepare_file(source: Path, target: Path, longest: float) -> None:
    """Turn an added audio or video file into the MP4 that browsers play and the renderer reads."""
    if not source.is_file():
        raise RuntimeError("The copy of this file is gone. Choose the file again.")
    try:
        out, _ = await _run(
            "ffprobe", "-v", "error", *SAFE_INPUT, "-show_entries",
            "format=duration:stream=codec_type,codec_name,pix_fmt,height:stream_disposition=attached_pic",
            "-of", "json", str(source),
        )  # fmt: skip
    except RuntimeError as exc:
        raise RuntimeError("This isn't an audio or video file the app can read.") from exc
    data = json.loads(out)
    audio = next((s for s in data["streams"] if s.get("codec_type") == "audio"), None)
    video = next(
        (
            s
            for s in data["streams"]
            if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")  # cover art
        ),
        None,
    )
    if audio is None:
        raise RuntimeError("This file has no sound.")
    if float(data["format"].get("duration") or 0) > longest:
        raise RuntimeError(f"Longer than {longest / 60:.0f} minutes, so this one can't be added.")

    args = ["-map", "0:a:0", "-c:a", *(["copy"] if audio["codec_name"] == "aac" else ["aac", "-b:a", "256k"])]
    if video:
        plays_as_is = video["codec_name"] == "h264" and video.get("pix_fmt") == "yuv420p" and video["height"] <= 1080
        args += ["-map", "0:V:0"]
        args += (
            ["-c:v", "copy"]
            if plays_as_is
            else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                  "-vf", "scale=-2:'2*trunc(min(1080,ih)/2)'"]
        )  # fmt: skip
    partial = target.with_name(f"{target.stem}.partial.mp4")
    try:
        await _run(
            "ffmpeg", "-y", "-v", "error", *SAFE_INPUT, "-i", str(source), *args,
            "-map_metadata", "-1", "-movflags", "+faststart", str(partial),
        )  # fmt: skip
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)


def waveform_peaks(samples: np.ndarray, points: int = WAVEFORM_POINTS) -> list[float]:
    """Peak level per slice, scaled so the loudest slice is 1."""
    if samples.size == 0:
        return []
    chunks = np.array_split(np.abs(samples), min(points, samples.size))
    peaks = np.array([c.max() for c in chunks])
    top = peaks.max()
    return [round(float(p), 3) for p in (peaks / top if top > 0 else peaks)]


def estimate_bpm(samples: np.ndarray, rate: int = ANALYSIS_RATE) -> float | None:
    """Estimate tempo from how regularly new sounds start. None when there is no clear beat."""
    limit = rate * 120
    if samples.size > limit:  # the middle two minutes are enough, and skip slow intros
        begin = (samples.size - limit) // 2
        samples = samples[begin : begin + limit]
    size = 1024
    if samples.size < rate * 8:
        return None

    frames = np.lib.stride_tricks.sliding_window_view(samples, size)[::HOP]
    window = np.hanning(size).astype(np.float32)
    previous, flux = None, []
    for start in range(0, len(frames), 2048):  # in blocks, to keep memory low
        levels = np.log1p(10 * np.abs(np.fft.rfft(frames[start : start + 2048] * window, axis=1)))
        joined = levels if previous is None else np.vstack([previous, levels])
        flux.append(np.maximum(np.diff(joined, axis=0), 0).sum(axis=1))
        previous = levels[-1:]
    onset = np.concatenate(flux)
    smooth = np.convolve(onset, np.ones(43) / 43, mode="same")
    onset = np.maximum(onset - smooth, 0)
    onset -= onset.mean()

    n = onset.size
    spectrum = np.fft.rfft(onset, 2 * n)
    corr = np.fft.irfft(np.abs(spectrum) ** 2)[:n]
    if corr[0] <= 0:
        return None
    corr = corr / corr[0]

    fps = rate / HOP
    lags = np.arange(int(fps * 60 / 200), int(fps * 60 / 55) + 1)
    # Beats also line up two and four beats later, which separates them from noise
    support = corr[lags] + 0.5 * corr[2 * lags] + 0.5 * corr[4 * lags]
    preference = np.exp(-0.5 * (np.log2(fps * 60 / lags / 115) / 0.8) ** 2)
    best = int(lags[np.argmax(support * preference)])
    if corr[best] < 0.06:
        return None

    # Measure over four beats for a finer reading
    around = np.arange(4 * best - 3, 4 * best + 4)
    peak = int(around[np.argmax(corr[around])])
    a, b, c = corr[peak - 1], corr[peak], corr[peak + 1]
    curve = a - 2 * b + c
    offset = 0.5 * (a - c) / curve if curve else 0.0
    return round(float(fps * 60 * 4 / (peak + offset)), 1)


async def analyze(path: Path) -> Analysis:
    raw, _ = await _run(
        "ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(ANALYSIS_RATE), "-f", "f32le", "-"
    )
    samples = np.frombuffer(raw, dtype=np.float32)
    waveform, bpm = await asyncio.to_thread(lambda: (waveform_peaks(samples), estimate_bpm(samples)))

    _, log = await _run(
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", "ebur128=framelog=verbose", "-f", "null", "-"
    )
    readings = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)
    loudness = float(readings[-1]) if readings else None
    if loudness is not None and loudness <= -70:  # silence
        loudness = None
    return Analysis(bpm=bpm, loudness_lufs=loudness, waveform=waveform)
