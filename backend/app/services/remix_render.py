"""Builds and runs the FFmpeg command that joins song sections into one remix."""

import asyncio
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

TARGET_LUFS = -14.0  # what YouTube plays music at
MAX_TEMPO_CHANGE = 0.12  # beyond this, stretching becomes audible
WIDTH, HEIGHT, FPS = 1920, 1080, 30


@dataclass
class Section:
    path: Path
    has_video: bool
    start: float
    end: float
    crossfade: float = 0.0  # overlap with the next section
    gain_db: float = 0.0
    bpm: float | None = None
    loudness_lufs: float | None = None
    rate: float = 1.0

    @property
    def length(self) -> float:
        return (self.end - self.start) / self.rate


def tempo_rate(bpm: float | None, target: float | None) -> float:
    """Speed that brings bpm to target, or 1 when they are too far apart.

    Half and double tempo count as a match, because the beats still line up.
    """
    if not bpm or not target:
        return 1.0
    rate = min((target / bpm, target / bpm * 2, target / bpm / 2), key=lambda r: abs(r - 1))
    return rate if abs(rate - 1) <= MAX_TEMPO_CHANGE else 1.0


def apply_tempo_match(sections: list[Section]) -> None:
    """Match every section to the tempo of the first one that has a clear beat."""
    target = next((s.bpm for s in sections if s.bpm), None)
    for section in sections:
        section.rate = tempo_rate(section.bpm, target)


def total_length(sections: list[Section]) -> float:
    return sum(s.length for s in sections) - sum(s.crossfade for s in sections[:-1])


def _gain(section: Section) -> float:
    level = 0.0
    if section.loudness_lufs is not None:
        level = max(-12.0, min(9.0, TARGET_LUFS - section.loudness_lufs))
    return level + section.gain_db


def build_command(sections: list[Section], output: Path, video: bool) -> list[str]:
    args = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-nostats", "-progress", "pipe:1"]
    for s in sections:
        args += ["-ss", f"{s.start:.3f}", "-t", f"{s.end - s.start:.3f}", "-i", str(s.path)]

    graph: list[str] = []
    for i, s in enumerate(sections):
        stretch = f"rubberband=tempo={s.rate:.6f}," if s.rate != 1 else ""
        # Pad then trim, so sound and picture are exactly as long as planned
        graph.append(
            f"[{i}:a:0]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,{stretch}"
            f"volume={_gain(s):.2f}dB,apad,atrim=end={s.length:.3f},asetpts=PTS-STARTPTS[a{i}]"
        )
        if video:
            source = (
                f"[{i}:v:0]setpts=(PTS-STARTPTS)/{s.rate:.6f},"
                f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease,"
                f"pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2,setsar=1,"
                f"fps={FPS},tpad=stop=-1:stop_mode=clone,"
                if s.has_video
                else f"color=black:s={WIDTH}x{HEIGHT}:r={FPS},"
            )
            graph.append(f"{source}format=yuv420p,trim=end={s.length:.3f},setpts=PTS-STARTPTS,settb=AVTB[v{i}]")

    audio, picture, elapsed = "a0", "v0", sections[0].length
    for i in range(1, len(sections)):
        fade = sections[i - 1].crossfade
        if fade > 0:
            graph.append(f"[{audio}][a{i}]acrossfade=d={fade:.3f}:c1=qsin:c2=qsin[am{i}]")
        else:
            graph.append(f"[{audio}][a{i}]concat=n=2:v=0:a=1[am{i}]")
        if video:
            if fade > 0:
                graph.append(
                    f"[{picture}][v{i}]xfade=transition=fade:duration={fade:.3f}:offset={elapsed - fade:.3f},"
                    f"fps={FPS},settb=AVTB[vm{i}]"
                )
            else:
                graph.append(f"[{picture}][v{i}]concat=n=2:v=1:a=0,fps={FPS},settb=AVTB[vm{i}]")
            picture = f"vm{i}"
        audio = f"am{i}"
        elapsed += sections[i].length - fade

    graph.append(f"[{audio}]alimiter=limit=0.89:level=false[aout]")  # stops overlaps from clipping
    args += ["-filter_complex", ";".join(graph), "-map", "[aout]"]
    if video:
        args += ["-map", f"[{picture}]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20"]
        args += ["-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart"]
    else:
        args += ["-c:a", "libmp3lame", "-b:a", "320k"]
    return [*args, str(output)]


async def render(sections: list[Section], output: Path, video: bool, on_progress: Callable[[int], None]) -> None:
    """Render to output. Cancelling the task stops FFmpeg and removes the partial file."""
    total = total_length(sections)
    partial = output.with_name(f"{output.stem}.partial{output.suffix}")
    process = await asyncio.create_subprocess_exec(
        *build_command(sections, partial, video),
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    errors: deque[str] = deque(maxlen=5)

    async def read_errors() -> None:
        async for line in process.stderr:
            errors.append(line.decode(errors="replace").strip())

    reader = asyncio.create_task(read_errors())
    try:
        async for line in process.stdout:
            key, _, value = line.decode().strip().partition("=")
            if key == "out_time_us" and value.isdigit():
                on_progress(min(99, int(int(value) / 1_000_000 / total * 100)))
        code = await process.wait()
        await reader
        if code != 0:
            raise RuntimeError(errors[-1] if errors else "FFmpeg could not make this remix.")
        partial.replace(output)
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
        reader.cancel()
        partial.unlink(missing_ok=True)
