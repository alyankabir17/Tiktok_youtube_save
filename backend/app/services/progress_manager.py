"""What each running download is doing, so the page can show a real progress bar.

Kept in memory: the numbers only matter while the download runs.
"""

import time
import uuid

import yt_dlp
from yt_dlp.postprocessor import PostProcessor

FORGET_AFTER = 1800  # seconds without news

_jobs: dict[uuid.UUID, dict] = {}


def start(job_id: uuid.UUID | None) -> None:
    now = time.monotonic()
    for old in [key for key, job in _jobs.items() if now - job["seen"] > FORGET_AFTER]:
        del _jobs[old]
    _update(job_id, stage="starting", percent=None, downloaded_bytes=0, total_bytes=None, speed=None, eta=None)


def get(job_id: uuid.UUID) -> dict | None:
    return _jobs.get(job_id)


def finish(job_id: uuid.UUID | None) -> None:
    _jobs.pop(job_id, None)


def _update(job_id: uuid.UUID | None, **values) -> None:
    if job_id:
        _jobs[job_id] = _jobs.get(job_id, {}) | values | {"seen": time.monotonic()}


def _size(part: dict) -> int | None:
    return part.get("filesize") or part.get("filesize_approx")


def watch(ydl: yt_dlp.YoutubeDL, job_id: uuid.UUID | None) -> None:
    """Report a download made by ydl.

    Video and sound often come as two files. Their sizes are added up first, so the bar fills once.
    """
    if job_id is None:
        return
    sizes: list[int | None] = [None]
    done = [0]  # bytes of the parts already finished
    best = [0.0]

    class ReadSizes(PostProcessor):
        def run(self, info):
            sizes[:] = [_size(part) for part in info.get("requested_formats") or [info]]
            done[0], best[0] = 0, 0.0
            return [], info

    finished: list[int] = []

    def on_progress(event: dict) -> None:
        part = len(finished)
        so_far = event.get("downloaded_bytes") or 0
        if part < len(sizes):
            sizes[part] = event.get("total_bytes") or sizes[part] or event.get("total_bytes_estimate")
        if event["status"] == "finished":
            size = event.get("total_bytes") or so_far
            if part < len(sizes):
                sizes[part] = size
            finished.append(size)
            done[0] += size
            so_far = 0
        elif event["status"] != "downloading":
            return
        downloaded = done[0] + so_far
        total = sum(sizes) if all(sizes) else None
        speed = event.get("speed")
        if total:
            # Sizes can be estimates that change, but the bar never goes back
            best[0] = max(best[0], min(100.0, downloaded / total * 100))
        _update(
            job_id,
            stage="downloading",
            percent=round(best[0], 1) if total else None,
            downloaded_bytes=downloaded,
            total_bytes=max(total, downloaded) if total else None,
            speed=round(speed) if speed else None,
            eta=round(max(0, total - downloaded) / speed) if total and speed else None,
        )

    def on_postprocess(event: dict) -> None:
        stage = {"Merger": "joining", "ExtractAudio": "converting"}.get(event["postprocessor"])
        if stage and event["status"] == "started":
            _update(job_id, stage=stage, percent=None, speed=None, eta=None)

    ydl.add_post_processor(ReadSizes(ydl), when="before_dl")
    ydl.add_progress_hook(on_progress)
    ydl.add_postprocessor_hook(on_postprocess)
