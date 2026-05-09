#!/usr/bin/env python3
"""A small ffmpeg-based helper for creating Douyin-style vertical videos.

The tool focuses on common short-video edits: converting footage to 9:16,
adding hook/CTA text, optional timed captions, speed changes, and mixing in
background music. It builds an ffmpeg command and can either run it or print it
with --dry-run for review.
"""

from __future__ import annotations

import argparse
import csv
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

CANVAS_WIDTH = 1080
CANVAS_HEIGHT = 1920
DEFAULT_FONT_SIZE = 62


@dataclass(frozen=True)
class TimedCaption:
    start: float
    end: float
    text: str


def shell_join(command: Sequence[str]) -> str:
    """Return a shell-safe preview of a command."""
    return shlex.join(command)


def escape_drawtext(text: str) -> str:
    """Escape text for ffmpeg drawtext values."""
    replacements = {
        "\\": r"\\",
        ":": r"\:",
        "'": r"\'",
        "%": r"\%",
        "\n": r"\\n",
    }
    return "".join(replacements.get(char, char) for char in text)


def parse_time(value: str) -> float:
    """Parse seconds or HH:MM:SS.mmm into seconds."""
    value = value.strip()
    if not value:
        raise ValueError("time value cannot be empty")
    if ":" not in value:
        return float(value)

    parts = value.split(":")
    if len(parts) > 3:
        raise ValueError(f"invalid time value: {value}")

    seconds = 0.0
    for part in parts:
        seconds = seconds * 60 + float(part)
    return seconds


def read_captions(path: Path) -> list[TimedCaption]:
    """Read CSV captions with columns: start,end,text."""
    captions: list[TimedCaption] = []
    with path.open("r", encoding="utf-8-sig", newline="") as file_obj:
        reader = csv.DictReader(file_obj)
        required = {"start", "end", "text"}
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(
                f"caption file is missing required columns: {', '.join(sorted(missing))}"
            )
        for line_number, row in enumerate(reader, start=2):
            start = parse_time(row["start"] or "")
            end = parse_time(row["end"] or "")
            text = (row["text"] or "").strip()
            if end <= start:
                raise ValueError(f"caption line {line_number} has end <= start")
            if not text:
                raise ValueError(f"caption line {line_number} has empty text")
            captions.append(TimedCaption(start=start, end=end, text=text))
    return captions


def drawtext_filter(
    text: str,
    *,
    y: str,
    font_size: int = DEFAULT_FONT_SIZE,
    enable: str | None = None,
    box_color: str = "black@0.55",
) -> str:
    """Create a centered drawtext filter."""
    parts = [
        "drawtext",
        f"text='{escape_drawtext(text)}'",
        "fontcolor=white",
        f"fontsize={font_size}",
        "box=1",
        f"boxcolor={box_color}",
        "boxborderw=28",
        "x=(w-text_w)/2",
        f"y={y}",
    ]
    if enable:
        parts.append(f"enable='{enable}'")
    return ":".join(parts)


def build_video_filters(
    *,
    speed: float,
    title: str | None,
    cta: str | None,
    captions: Iterable[TimedCaption],
) -> str:
    """Build the vf filtergraph for a portrait Douyin video."""
    if speed <= 0:
        raise ValueError("speed must be greater than 0")

    filters = [
        f"scale={CANVAS_WIDTH}:{CANVAS_HEIGHT}:force_original_aspect_ratio=increase",
        f"crop={CANVAS_WIDTH}:{CANVAS_HEIGHT}",
        "fps=30",
        "format=yuv420p",
    ]
    if speed != 1:
        filters.append(f"setpts=PTS/{speed:g}")
    if title:
        filters.append(drawtext_filter(title, y="140", font_size=72, box_color="red@0.72"))
    for caption in captions:
        enable = f"between(t,{caption.start:.3f},{caption.end:.3f})"
        filters.append(drawtext_filter(caption.text, y="h*0.72", enable=enable))
    if cta:
        filters.append(drawtext_filter(cta, y="h-260", font_size=58, box_color="black@0.65"))
    return ",".join(filters)


def build_ffmpeg_command(args: argparse.Namespace) -> list[str]:
    """Build an ffmpeg command from parsed arguments."""
    captions = read_captions(args.caption_file) if args.caption_file else []
    command: list[str] = ["ffmpeg", "-y"]

    if args.start:
        command.extend(["-ss", args.start])
    command.extend(["-i", str(args.input)])
    if args.music:
        command.extend(["-stream_loop", "-1", "-i", str(args.music)])
    if args.duration:
        command.extend(["-t", args.duration])

    video_filters = build_video_filters(
        speed=args.speed,
        title=args.title,
        cta=args.cta,
        captions=captions,
    )
    command.extend(["-vf", video_filters])

    if args.music:
        command.extend(
            [
                "-filter_complex",
                f"[0:a]volume={args.original_volume}[voice];"
                f"[1:a]volume={args.music_volume}[music];"
                "[voice][music]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map",
                "0:v:0",
                "-map",
                "[aout]",
            ]
        )
    else:
        command.extend(["-map", "0:v:0", "-map", "0:a?"])

    command.extend(
        [
            "-c:v",
            "libx264",
            "-preset",
            args.preset,
            "-crf",
            str(args.crf),
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-movflags",
            "+faststart",
            str(args.output),
        ]
    )
    return command


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a 1080x1920 Douyin-style edit from a source video."
    )
    parser.add_argument("input", type=Path, help="Source video file")
    parser.add_argument("output", type=Path, help="Edited output video file")
    parser.add_argument("--start", help="Optional trim start, e.g. 3.5 or 00:00:03.5")
    parser.add_argument("--duration", help="Optional output duration, e.g. 15")
    parser.add_argument("--speed", type=float, default=1.0, help="Playback speed multiplier")
    parser.add_argument("--title", help="Top hook text shown for the whole clip")
    parser.add_argument("--cta", help="Bottom call-to-action text shown for the whole clip")
    parser.add_argument(
        "--caption-file",
        type=Path,
        help="CSV with start,end,text columns for timed captions",
    )
    parser.add_argument("--music", type=Path, help="Optional background music file")
    parser.add_argument(
        "--original-volume",
        type=float,
        default=1.0,
        help="Original audio volume when music is mixed in",
    )
    parser.add_argument(
        "--music-volume",
        type=float,
        default=0.18,
        help="Background music volume when music is mixed in",
    )
    parser.add_argument("--crf", type=int, default=20, help="x264 CRF quality value")
    parser.add_argument(
        "--preset",
        default="medium",
        choices=["ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow"],
        help="x264 preset",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the ffmpeg command without running it",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    command = build_ffmpeg_command(args)

    if args.dry_run:
        print(shell_join(command))
        return 0

    if shutil.which("ffmpeg") is None:
        print("ffmpeg is required. Install it or rerun with --dry-run.", file=sys.stderr)
        return 127

    subprocess.run(command, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
