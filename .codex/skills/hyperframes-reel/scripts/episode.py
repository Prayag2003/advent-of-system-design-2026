#!/usr/bin/env python3
"""Build an editable HyperFrames reel and export it using the original recording."""

import argparse
from fractions import Fraction
from html import escape
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

WIDTH, HEIGHT = 1080, 1920
VIDEO_TOP, VIDEO_HEIGHT = 439, 680
HYPERFRAMES_VERSION = "0.10.6"


def run(*command):
    subprocess.run(command, check=True)


def inspect(source):
    data = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format",
        "-of", "json", str(source),
    ]))
    video = next(s for s in data["streams"] if s["codec_type"] == "video")
    audio = next((s for s in data["streams"] if s["codec_type"] == "audio"), {})
    rate = Fraction(video["avg_frame_rate"])
    if rate <= 0:
        rate = Fraction(video["r_frame_rate"])
    if rate <= 0:
        raise ValueError("Could not determine the source frame rate.")
    duration = float(video.get("duration") or data["format"]["duration"])
    return video, audio, str(min(rate, 60)), duration


def validate_chapters(chapters, duration):
    starts = [float(chapter["start"]) for chapter in chapters]
    if not starts or starts[0] != 0 or starts[-1] >= duration:
        raise ValueError("Start the first chapter at 0 and keep every start inside the recording.")
    if any(a >= b for a, b in zip(starts, starts[1:])):
        raise ValueError("Chapter starts must increase.")
    for chapter in chapters:
        cards = chapter.get("cards", [])
        if not chapter["title"].strip() or len(cards) > 3:
            raise ValueError("Give each chapter a title and no more than three cards.")
        if any(not isinstance(card, list) or len(card) != 2 for card in cards):
            raise ValueError("Use [label, detail] for each card.")
    return starts


def create(source, brief_path, project, side_trim):
    if project.exists():
        raise ValueError(f"Project already exists: {project}")
    source = source.resolve(strict=True)
    brief = json.loads(brief_path.read_text())
    video, audio, rate, duration = inspect(source)
    chapters = brief["chapters"]
    times = validate_chapters(chapters, duration)
    if not 0 <= side_trim < video["width"] / 4:
        raise ValueError("Side trim must be smaller than one quarter of the source width.")
    scale = min(WIDTH / (video["width"] - 2 * side_trim), VIDEO_HEIGHT / video["height"])
    width = round(video["width"] * scale / 2) * 2
    height = round(video["height"] * scale / 2) * 2
    left, top = (WIDTH - width) // 2, VIDEO_TOP + (VIDEO_HEIGHT - height) // 2

    project.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="hyperframes-reel-", dir=project.parent) as scratch:
        draft = Path(scratch) / "project"
        (draft / "compositions").mkdir(parents=True)
        (draft / "assets").mkdir()
        preview = draft / "assets" / "preview.mp4"
        compatible = video["codec_name"] == "h264" and audio.get("codec_name") in (None, "aac")
        codecs = ("-c", "copy") if compatible else (
            "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac"
        )
        if compatible and source.suffix.lower() == ".mp4":
            try:
                os.link(source, preview)
            except OSError:
                shutil.copy2(source, preview)
        else:
            run("ffmpeg", "-v", "error", "-nostdin", "-i", str(source), "-map", "0:v:0",
                "-map", "0:a:0?", *codecs, "-movflags", "+faststart", str(preview))
        shutil.copy2(Path(__file__).resolve().parent.parent / "assets" / "reel.css", draft / "style.css")
        hosts = []
        for number, (chapter, start, end) in enumerate(zip(chapters, times, times[1:] + [duration]), 1):
            chapter_id = f"chapter-{number:02}"
            cards = '<span class="arrow" aria-hidden="true">→</span>'.join(
                f'<span class="node"><b>{escape(label)}</b><small>{escape(detail)}</small></span>'
                for label, detail in chapter.get("cards", [])
            )
            (draft / "compositions" / f"{chapter_id}.html").write_text(
                f'<template>\n  <section id="root" class="panel" data-composition-id="{chapter_id}" '
                f'data-width="{WIDTH}" data-height="{HEIGHT}" data-no-timeline>\n'
                f'    <h1>{escape(chapter["title"])}</h1>\n    <div class="diagram">{cards}</div>\n'
                '  </section>\n</template>\n'
            )
            hosts.append(
                f'    <div id="{chapter_id}" class="clip" data-composition-id="{chapter_id}" '
                f'data-composition-src="compositions/{chapter_id}.html" data-start="{start:.6f}" '
                f'data-duration="{end-start:.6f}" data-track-index="1" data-track-kind="graphics" '
                f'data-width="{WIDTH}" data-height="{HEIGHT}" data-no-timeline></div>'
            )

        label = escape(brief["series"])
        episode = escape(brief["episode"])
        sound = 'data-has-audio="true"' if audio else "muted"
        (draft / "index.html").write_text(
            '<!doctype html>\n<html lang="en">\n<head><meta charset="utf-8">'
            f'<title>{episode} · {label}</title><link rel="stylesheet" href="style.css"></head>\n'
            '<body>\n'
            f'  <main id="stage" data-composition-id="reel" data-start="0" data-duration="{duration:.6f}" '
            f'data-width="{WIDTH}" data-height="{HEIGHT}" data-fps="30" data-no-timeline>\n'
            f'    <header><span>{label}</span><span>{episode}</span></header>\n'
            '    <!-- recording:begin -->\n'
            f'    <video id="recording" class="clip" data-layout-allow-overflow data-start="0" '
            f'data-duration="{duration:.6f}" data-track-index="0" src="assets/preview.mp4" {sound} playsinline '
            f'style="position:absolute;left:{left}px;top:{top}px;width:{width}px;height:{height}px"></video>\n'
            '    <!-- recording:end -->\n' + "\n".join(hosts) + "\n  </main>\n</body>\n</html>\n"
        )
        (draft / "episode.json").write_text(json.dumps({
            "source": os.path.relpath(source, project.resolve()), "rate": rate, "width": width, "height": height,
            "left": left, "top": top, "duration": duration,
        }, indent=2) + "\n")
        draft.rename(project)
    print(f"Created editable project: {project.resolve()}")


def hyperframes_command():
    local = shutil.which("hyperframes")
    if not local:
        installed_tool = Path("/private/tmp/advent-hf-tools/node_modules/.bin/hyperframes")
        if installed_tool.is_file():
            local = str(installed_tool)
    return [local] if local else ["npx", "--yes", f"hyperframes@{HYPERFRAMES_VERSION}"]


def render(project, output):
    if output.exists() or output.suffix.lower() != ".mp4":
        raise ValueError("Choose a new .mp4 output path.")
    settings = json.loads((project / "episode.json").read_text())
    source = (project / settings["source"]).resolve(strict=True)
    _, audio, _, _ = inspect(source)
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="hyperframes-render-", dir=output.parent) as scratch:
        staging = Path(scratch)
        graphics = staging / "graphics"
        shutil.copytree(project, graphics, ignore=shutil.ignore_patterns(
            ".hyperframes", ".transcode-cache", ".waveform-cache", ".thumbnails", "preview.mp4", "renders",
        ))
        index = graphics / "index.html"
        markup = index.read_text()
        start = markup.index("<!-- recording:begin -->")
        end = markup.index("<!-- recording:end -->", start) + len("<!-- recording:end -->")
        index.write_text(markup[:start] + markup[end:])
        background = staging / "graphics.mp4"
        command = hyperframes_command()
        environment = {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1"}
        subprocess.run(command + ["lint", str(graphics)], check=True, env=environment)
        subprocess.run(command + [
            "render", str(graphics), "--strict", "--quality", "looks", "-o", str(background),
        ], check=True, env=environment)
        w, h = settings["width"], settings["height"]
        x, y = settings["left"], settings["top"]
        rate = settings["rate"]
        footage = f"scale={w}:{h}:flags=lanczos+accurate_rnd,setsar=1,format=yuv444p"
        if x < 0:
            footage += f",crop={WIDTH}:{h}:{-x}:0"
            x = 0
        filters = (
            f"[0:v]fps={rate},format=yuv444p[graphics];[1:v]{footage}[source];"
            f"[graphics][source]overlay=x={x}:y={y}:format=yuv444,format=yuv420p[v]"
        )
        audio_options = ("-c:a", "copy") if audio.get("codec_name") == "aac" else ("-c:a", "aac", "-b:a", "192k")
        candidate = staging / "finished.mp4"
        run("ffmpeg", "-v", "error", "-nostdin", "-i", str(background), "-i", str(source),
            "-filter_complex", filters, "-map", "[v]", "-map", "1:a:0?", "-t", str(settings["duration"]),
            "-c:v", "libx264", "-preset", "fast", "-crf", "13", "-pix_fmt", "yuv420p",
            *audio_options, "-movflags", "+faststart", str(candidate))
        candidate.rename(output)
    print(f"Exported: {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("create")
    build.add_argument("source", type=Path)
    build.add_argument("brief", type=Path)
    build.add_argument("project", type=Path)
    build.add_argument("--trim-side-px", type=int, default=0)
    export = commands.add_parser("render")
    export.add_argument("project", type=Path)
    export.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "create":
        create(args.source, args.brief, args.project, args.trim_side_px)
    else:
        render(args.project, args.output)


if __name__ == "__main__":
    main()
