"""Prepare and render narrated Advent episodes from recordings and slide assets."""

import argparse
import json
import math
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageColor, ImageDraw, ImageFont

FPS = 60
INK, MUTED, SIGNAL = "#f1f6ff", "#b9c8e4", "#a9e8ff"
AMBER = "#ffda8f"
FORMATS = {
    "landscape": (1920, 1080),
    "portrait": (1080, 1920),
}


def run(command):
    subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-nostdin", "-n", *map(str, command)], check=True)


@lru_cache
def font(size, bold=False):
    face = ImageFont.truetype("/System/Library/Fonts/SFNS.ttf", size)
    face.set_variation_by_name("Bold" if bold else "Regular")
    return face


def label(draw, xy, text, size, color=INK, bold=False, spacing=9):
    draw.multiline_text(xy, text, font=font(size, bold), fill=color, spacing=spacing)


def stamp(value):
    return round(value * FPS)


def seconds(frames):
    return f"{frames / FPS:.9f}"


def retained(start, end, gaps):
    cursor = start
    result = []
    for gap_start, gap_end in gaps:
        if gap_end <= cursor or gap_start >= end:
            continue
        if cursor < gap_start:
            result.append((cursor, gap_start))
        cursor = max(cursor, gap_end)
    if cursor < end:
        result.append((cursor, end))
    return result


def clip_length(parts):
    return sum(b-a for a, b in parts)


@lru_cache
def plate_background(width, height, mode):
    field = Image.new("RGB", (96, 96))
    base = ImageColor.getrgb("#0b1020")
    violet = ImageColor.getrgb("#273058")
    blue = ImageColor.getrgb("#123544")
    pixels = []
    for y in range(96):
        for x in range(96):
            u, v = x/95, y/95
            a = .85*math.exp(-5*((u-.78)**2+(v-.07)**2))
            b = .67*math.exp(-7*((u-.12)**2+(v-.73)**2))
            strength = 1 if width > height else min(1, max(0, (0.69-v)*13))
            if width > height and mode == "presenter":
                strength = min(1, max(0, (0.60-u)*9))
            pixels.append(tuple(round((p+a*(c-p)+b*(d-p))*strength) for p,c,d in zip(base,violet,blue)))
    field.putdata(pixels)
    return field.resize((width,height), Image.Resampling.BICUBIC)


def create_plate(folder, platform, scene, branding):
    width, height, *_ = FORMATS[platform]
    presenter = "asset" not in scene
    kind = "presenter" if presenter else "diagram"
    image = plate_background(width, height, kind).copy()
    draw = ImageDraw.Draw(image)
    title = Image.new("RGBA", (width,height))
    overlay = ImageDraw.Draw(title)

    if presenter and platform == "landscape":
        label(overlay, (104, 267), "ADVENT OF SYSTEM DESIGN   /   " + branding["day"].upper(), 25, SIGNAL, True)
        label(overlay, (101, 365), scene["title"], 88, INK, True, 2)
        label(overlay, (105, 620), scene["line"], 32, MUTED)
        overlay.rounded_rectangle((105, 325, 188, 331), radius=3, fill=AMBER)
        camera = (790, 0, 1130, 1080)
        artwork = None
    elif presenter:
        label(overlay, (66, 208), "ADVENT OF SYSTEM DESIGN   /   " + branding["day"].upper(), 30, SIGNAL, True)
        label(overlay, (61, 337), scene["title"], 108, INK, True, 0)
        label(overlay, (67, 641), scene["line"], 39, MUTED)
        overlay.rounded_rectangle((69, 289, 166, 296), radius=4, fill=AMBER)
        camera = (33, 799, 1014, 825)
        artwork = None
    elif platform == "landscape":
        artwork = (30, 30, 1360, 1020)
        camera = (1421, 619, 468, 395)
        draw.rounded_rectangle((1405, 30, 1891, 1050), radius=24, fill="#141d34", outline="#35486d", width=2)
        draw.rounded_rectangle((1420, 618, 1890, 1015), radius=16, fill="#080d18", outline="#35486d", width=2)
        label(overlay, (1453, 93), branding["day"].upper() + "  /  " + branding["topic"].upper(), 21, SIGNAL, True)
        overlay.rounded_rectangle((1455, 178, 1523, 183), radius=2, fill=AMBER)
        label(overlay, (1450, 230), scene["title"], 56, INK, True, 3)
        label(overlay, (1455, 455), scene["line"], 31, MUTED, spacing=13)
    else:
        artwork = (24, 307, 1032, 774)
        camera = (0, 0, 1080, 1920)
        draw.rounded_rectangle((21, 304, 1059, 1084), radius=22, fill="#141d34", outline="#40567c", width=2)
        label(overlay, (54, 157), branding["day"].upper() + "  /  " + branding["topic"].upper(), 27, SIGNAL, True)
        label(overlay, (52, 209), scene["short"], 62, INK, True, 0)
        overlay.rounded_rectangle((55, 284, 143, 289), radius=3, fill=AMBER)

    base = folder / f"{platform}-{scene['id']}-base.png"
    titles = folder / f"{platform}-{scene['id']}-title.png"
    image.save(base)
    title.save(titles)
    return base, titles, camera, artwork


def relative_visual_time(seconds_source, start, end, gaps):
    at = min(end, max(start, stamp(seconds_source)))
    return clip_length(retained(start, at, gaps)) / FPS


def animated_slide_filter(index, artwork, scene, start, end, gaps, duration):
    _, _, w, h = artwork
    if Path(scene["asset"]).suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
        return f"[{index}:v]scale={w}:{h}:flags=lanczos,setsar=1[diagram]"
    points = [(0.0, 0.0)]
    for at, slide_at in scene.get("beats", []):
        points.append((slide_at, relative_visual_time(at, start, end, gaps)))
    slide_end = scene.get("slide_end", 8.96)
    points.append((slide_end, max(points[-1][1]+.12, duration-.08)))
    sections = []
    for (source_a, target_a), (source_b, target_b) in zip(points, points[1:]):
        rate = (target_b-target_a)/(source_b-source_a)
        sections.append((source_b, f"({target_a:.7f}+({rate:.7f})*(T-{source_a:.7f}))"))
    warp = sections[-1][1]
    for limit, segment in reversed(sections[:-1]):
        warp = f"if(lt(T,{limit}),{segment},{warp})"
    return (f"[{index}:v]trim=end={slide_end + .001},scale={w}:{h}:flags=lanczos,setsar=1,"
            f"setpts='{warp}/TB',fps={FPS},tpad=stop_mode=clone:stop_duration=1[diagram]")


def camera_filter(parts, begin, platform, box, presenter, layout):
    filters = [f"[0:v]fps={FPS},setpts=PTS-STARTPTS[frames]"]
    if len(parts) == 1:
        filters.append(f"[frames]trim=end_frame={clip_length(parts)}[take]")
    else:
        filters.append(f"[frames]split={len(parts)}" + "".join(f"[v{i}]" for i in range(len(parts))))
        for i, (a,b) in enumerate(parts):
            filters.append(f"[v{i}]trim=start_frame={a-begin}:end_frame={b-begin},setpts=PTS-STARTPTS[p{i}]")
        filters.append("".join(f"[p{i}]" for i in range(len(parts)))+f"concat=n={len(parts)}:v=1:a=0[take]")
    _, _, w, h = box
    if platform == "landscape":
        crop = "crop=1130:1080:395:0," if presenter else "crop=1280:1080:320:0,"
        placement = f"scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,{crop}"
    elif layout == "portrait-bottom":
        crop = "crop=912:742:84:1054," if presenter else ""
        placement = f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,{crop}"
    elif presenter:
        placement = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
    else:
        placement = ("scale=900:700:force_original_aspect_ratio=increase,crop=900:700,"
                     "pad=1080:1920:90:1100:black,")
    filters.append(f"[take]{placement}scale={w}:{h}:flags=lanczos,setsar=1[camera]")
    return filters


def render_scene(folder, platform, source, index, scene, start, end, gaps, branding):
    width, height, *_ = FORMATS[platform]
    parts = retained(start, end, gaps)
    length = clip_length(parts)
    duration = length/FPS
    seek = parts[0][0]
    presenter = "asset" not in scene
    background, title, camera_box, artwork = create_plate(folder, platform, scene, branding)
    cam_x, cam_y, _, _ = camera_box
    inputs = ["-ss", seconds(seek-source["shift"]), "-i", source["file"], "-i", background, "-i", title]
    filters = camera_filter(parts, seek, platform, camera_box, presenter, source["layout"])
    if presenter or platform == "landscape":
        filters.extend([
            f"color=c=0x090d17:s={width}x{height}:r={FPS}[canvas]",
            "[canvas][1:v]overlay[base]",
        ])
    filters.append("[2:v]format=rgba,loop=loop=-1:size=1:start=0,setpts=N/(60*TB),"
                   "fade=t=in:st=0:d=0.23:alpha=1[title]")
    if artwork:
        artwork_x, artwork_y, _, _ = artwork
        inputs.extend(["-i", scene["asset"]])
        filters.append(animated_slide_filter(3, artwork, scene, start, end, gaps, duration))
        if platform=="portrait":
            # Show the matte only over the reserved diagram area.
            filters.append("[1:v]crop=1080:1127:0:0[upper]")
            filters.append("[camera][upper]overlay[with-camera]")
        else:
            filters.append(f"[base][camera]overlay=x={cam_x}:y={cam_y}[with-camera]")
        filters.append(f"[with-camera][diagram]overlay=x={artwork_x}:y={artwork_y}[content]")
    else:
        filters.append(f"[base][camera]overlay=x={cam_x}:y={cam_y}[content]")
    filters.append("[content][title]overlay=x='-16*pow(1-min(t/0.22,1),2)':y=0,format=yuv420p[out]")
    output = folder / f"{platform}-{index:02}.mp4"
    run([*inputs, "-filter_complex_threads", "2", "-filter_complex", ";".join(filters),
         "-map", "[out]", "-frames:v", length, "-an", "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "19", "-threads", "3", "-profile:v", "high", output])
    print(f"{platform:9} {index:02d} {scene['id']:14} {duration:5.2f}s", flush=True)
    return output


def finish(folder, platform, source, parts, segments):
    manifest = folder / f"{platform}-concat.txt"
    manifest.write_text("".join(f"file '{clip.name}'\n" for clip in segments))
    source_shift = source["shift"]
    graph = [f"[1:a]asplit={len(parts)}" + "".join(f"[a{i}]" for i in range(len(parts)))]
    for i, (start, end) in enumerate(parts):
        duration = (end-start)/FPS
        graph.append(f"[a{i}]atrim=start={seconds(start-source_shift)}:end={seconds(end-source_shift)},"
                     f"asetpts=PTS-STARTPTS,afade=t=in:d=0.006,afade=t=out:st={duration-.006:.7f}:d=0.006[s{i}]")
    graph.append("".join(f"[s{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1,"
                 "volume=1.5dB,alimiter=limit=0.84:attack=5:release=50:level=false:latency=1[audio]")
    output = source["output"]
    run(["-f", "concat", "-safe", "0", "-i", manifest, "-i", source["file"], "-filter_complex", ";".join(graph),
         "-map", "0:v:0", "-map", "[audio]", "-c:v", "copy", "-c:a", "aac", "-b:a", "224k",
         "-movflags", "+faststart", output])
    return output


def probe(path):
    command = ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]
    return json.loads(subprocess.check_output(command))


def time_range(start, stop, gaps):
    kept = retained(start, stop, gaps)
    return clip_length(kept)


def prepare_plan(path, platforms, output_dir):
    plan = json.loads(path.read_text())
    base = path.parent
    scenes = plan["scenes"]
    if not scenes:
        raise ValueError("The plan needs at least one scene.")
    if not all(re.fullmatch(r"[a-z0-9][a-z0-9-]*", s["id"]) for s in scenes):
        raise ValueError("Scene IDs must use lowercase letters, numbers, and hyphens.")
    if len({s["id"] for s in scenes}) != len(scenes):
        raise ValueError("Scene IDs must be unique.")
    starts = [stamp(s["at"]) for s in scenes]
    stop = stamp(plan["end"])
    ends = [*starts[1:], stop]
    if starts[0] < 0 or any(b <= a for a,b in zip(starts,ends)):
        raise ValueError("Scene times must increase from the first cue to the recording end.")
    gaps = sorted((stamp(a), stamp(b)) for a,b in plan.get("cuts", []))
    if any(a < starts[0] or b > stop or b <= a for a,b in gaps):
        raise ValueError("Cuts must have positive length and fall inside the edit.")
    if any(b > c for (_,b),(c,_) in zip(gaps,gaps[1:])):
        raise ValueError("Cuts must not overlap.")
    for scene, start, end in zip(scenes,starts,ends):
        length = time_range(start,end,gaps)
        if length < 1:
            raise ValueError(f"Cuts remove the entire {scene['id']} scene.")
        if "asset" not in scene:
            continue
        asset = (base / scene["asset"]).resolve()
        if not asset.is_file():
            raise ValueError(f"Missing slide asset: {asset}")
        scene["asset"] = str(asset)
        if asset.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
            continue
        media = probe(asset)
        slide_end = scene.get("slide_end", float(media["format"]["duration"]) - .04)
        if not 0 < slide_end <= float(media["format"]["duration"]):
            raise ValueError(f"slide_end exceeds the duration of {asset.name}.")
        scene["slide_end"] = slide_end
        source_beats = [relative_visual_time(a,start,end,gaps) for a,_ in scene.get("beats",[])]
        visual_beats = [b for _,b in scene.get("beats",[])]
        for beats, limit in ((source_beats,length/FPS),(visual_beats,slide_end)):
            if any(b <= a for a,b in zip([0,*beats],[*beats,limit])):
                raise ValueError(f"Beats in {scene['id']} need ascending times inside the scene and slide clip.")
    duration = time_range(starts[0],stop,gaps)
    if duration > stamp(plan.get("duration_limit", 300)):
        raise ValueError(f"The edit is {seconds(duration)}s, outside its configured duration limit.")

    sources = {}
    for platform in platforms:
        configuration = plan["sources"][platform]
        source = (base / configuration["file"]).resolve()
        output = (base / configuration["output"]).resolve()
        if output_dir:
            output = output_dir.resolve() / output.name
        if not source.is_file():
            raise ValueError(f"Missing camera recording: {source}")
        if output == source or output.suffix.lower() != ".mp4":
            raise ValueError(f"Choose an MP4 output distinct from the source: {output}")
        media = probe(source)
        if not {"audio", "video"}.issubset(stream["codec_type"] for stream in media["streams"]):
            raise ValueError(f"The recording needs both camera video and narration audio: {source}")
        shift = stamp(configuration.get("shift",0))
        kept = retained(starts[0],stop,gaps)
        first, last = kept[0][0], kept[-1][1]
        limit = min(float(s.get("duration", media["format"]["duration"]))
                    for s in media["streams"] if s["codec_type"] in ("audio", "video"))
        if first-shift < 0 or last-shift > stamp(limit):
            raise ValueError(f"The edit falls outside the {platform} recording. Check the time offset and endpoint.")
        layout = configuration.get("layout", "centered")
        if layout not in ("centered", "portrait-bottom"):
            raise ValueError(f"Unknown camera layout: {layout}")
        sources[platform] = {"file":source,"output":output,"shift":shift,"layout":layout}
    if len({info["output"] for info in sources.values()}) != len(sources):
        raise ValueError("Choose a separate output for each platform.")
    return plan["episode"], scenes, starts, ends, gaps, duration, sources


def timing_report(scenes, starts, gaps, duration):
    for scene, at in zip(scenes, starts):
        frames = time_range(starts[0],at,gaps)
        second = (frames+FPS-1)//FPS
        title = scene.get("short",scene["title"]).replace("\n"," ")
        print(f"{second//60:02}:{second%60:02}  {title}")
    print(f"Planned duration {duration/FPS:.2f}s",flush=True)


def publish(folder, platform, configuration, parts, segments, replace):
    destination = configuration["output"]
    destination.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix=".narrated-",dir=destination.parent) as work:
        temporary = Path(work) / destination.name
        output = finish(folder,platform,{**configuration,"output":temporary},parts,segments)
        media = probe(output)
        width,height = FORMATS[platform]
        video = next(s for s in media["streams"] if s["codec_type"]=="video")
        audio = next(s for s in media["streams"] if s["codec_type"]=="audio")
        if (video["width"], video["height"], int(video["nb_frames"])) != (width,height,clip_length(parts)):
            raise ValueError(f"Unexpected dimensions or frame count for {platform}.")
        if abs(float(video["duration"])-float(audio["duration"])) > 2/FPS:
            raise ValueError(f"Audio and picture lengths disagree for {platform}.")
        if replace:
            temporary.replace(destination)
        else:
            os.link(temporary, destination)
    print(f"Exported {destination}",flush=True)


def render_plan(args):
    saved = json.loads(args.plan.read_text())
    platforms = list(dict.fromkeys(args.platform or saved["sources"]))
    episode,scenes,starts,ends,gaps,duration,sources = prepare_plan(args.plan,platforms,args.output_dir)
    timing_report(scenes,starts,gaps,duration)
    if args.check:
        return
    if args.scene and args.scene not in {s["id"] for s in scenes}:
        raise ValueError(f"Unknown scene: {args.scene}")
    if args.scene and not args.work_dir:
        raise ValueError("Set --work-dir for a scene preview.")
    if not args.scene and not args.replace:
        for value in sources.values():
            if value["output"].exists():
                raise FileExistsError(f"{value['output']} already exists. Use --output-dir or --replace for a revision.")
    # A unique directory allows sequential and concurrent runs in the same review folder.
    if args.work_dir:
        args.work_dir.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix="narrated-",dir=args.work_dir) as scratch:
        folder = Path(scratch)
        with ThreadPoolExecutor(max_workers=args.jobs) as workers:
            jobs = {
                platform:[
                    workers.submit(render_scene,folder,platform,sources[platform],i,scene,start,end,gaps,episode)
                    for i,(scene,start,end) in enumerate(zip(scenes,starts,ends))
                    if args.scene is None or scene["id"]==args.scene
                ]
                for platform in platforms
            }
            for platform,futures in jobs.items():
                segments = [future.result() for future in futures]
                if args.scene:
                    target = args.work_dir / segments[0].name
                    if args.replace:
                        segments[0].replace(target)
                    else:
                        os.link(segments[0], target)
                    print(f"Preview: {target}")
                else:
                    publish(folder,platform,sources[platform],retained(starts[0],ends[-1],gaps),segments,args.replace)


def words(text):
    return re.findall(r"[^\W_]+",re.sub(r"(?<=\d),(?=\d)","",text).casefold())


def find_cue(transcript, phrase, previous):
    query = words(phrase)
    if not query:
        raise ValueError("The narration cue is empty.")
    hits = [
        transcript[i][1] for i in range(len(transcript)-len(query)+1)
        if transcript[i][1]>previous and [word for word,_ in transcript[i:i+len(query)]]==query
    ]
    if len(hits)!=1:
        positions = ", ".join(f"{t:.2f}s" for t in hits)
        detail = f"multiple matches at {positions}" if hits else "no match"
        raise ValueError(f"Cue {phrase!r} has {detail}. Use a longer phrase or set the exact source time.")
    return hits[0]


def draft_plan(args):
    plan = json.loads(args.cues.read_text())
    records = json.loads(args.transcript.read_text())
    transcript = [(token,w["start"]) for w in records for token in words(w["word"])]
    base = args.cues.resolve().parent
    output_base = args.plan.resolve().parent

    def relative(value):
        return os.path.relpath((base/value).resolve(),output_base)

    previous = -1
    for scene in plan["scenes"]:
        if "cue" in scene:
            scene["at"] = find_cue(transcript,scene.pop("cue"), previous)
        if scene["at"] <= previous:
            raise ValueError(f"Scene {scene['id']} starts before its preceding cue.")
        previous = scene["at"]
        for beat in scene.get("beats",[]):
            if isinstance(beat[0],str):
                beat[0] = find_cue(transcript,beat[0],previous)
            if beat[0] <= previous:
                raise ValueError(f"Beat timing is out of order in {scene['id']}.")
            previous = beat[0]
        if "asset" in scene:
            scene["asset"] = relative(scene["asset"])
    for source in plan["sources"].values():
        for key in ("file","output"):
            source[key] = relative(source[key])
    args.plan.parent.mkdir(parents=True,exist_ok=True)
    with args.plan.open("x") as f:
        json.dump(plan,f,ensure_ascii=False,indent=2)
        f.write("\n")
    print(f"Review source times in {args.plan}, then run render --check.")


def transcribe(args):
    try:
        from faster_whisper import WhisperModel
        import numpy
    except ImportError as exc:
        raise ValueError("Install faster-whisper in the local transcription environment. See the skill README.") from exc
    if args.transcript.exists():
        raise FileExistsError(f"{args.transcript} already exists.")
    pcm = subprocess.check_output(["ffmpeg","-v","error","-nostdin","-i",str(args.recording),
                                   "-vn","-ac","1","-ar","16000","-f","s16le","-"])
    samples = numpy.frombuffer(pcm,dtype="<i2").astype(numpy.float32)/32768
    model = WhisperModel(args.model,device="cpu",compute_type="int8",download_root=args.model_dir)
    segments,_ = model.transcribe(samples,language=args.language,beam_size=4,word_timestamps=True)
    records = [{"word":w.word,"start":w.start,"end":w.end} for s in segments for w in s.words or []]
    args.transcript.parent.mkdir(parents=True,exist_ok=True)
    with args.transcript.open("x") as f:
        json.dump(records,f,ensure_ascii=False,indent=2)
        f.write("\n")
    print(f"Saved {len(records)} timestamped words to {args.transcript}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True,dest="command")
    render = commands.add_parser("render",help="Validate, preview, or render an episode plan")
    render.add_argument("plan",type=Path)
    render.add_argument("--platform",choices=FORMATS,action="append")
    render.add_argument("--scene",help="Render a silent, single-scene preview")
    render.add_argument("--work-dir",type=Path)
    render.add_argument("--output-dir",type=Path)
    render.add_argument("--replace",action="store_true")
    render.add_argument("--check",action="store_true")
    render.add_argument("--jobs",type=int,default=4,choices=range(1,9))
    render.set_defaults(action=render_plan)

    draft = commands.add_parser("draft",help="Resolve spoken cues in a plan using a timestamped transcript")
    draft.add_argument("cues",type=Path)
    draft.add_argument("transcript",type=Path)
    draft.add_argument("plan",type=Path)
    draft.set_defaults(action=draft_plan)

    speech = commands.add_parser("transcribe",help="Create timestamped words locally with Faster Whisper")
    speech.add_argument("recording",type=Path)
    speech.add_argument("transcript",type=Path)
    speech.add_argument("--model",default="base.en")
    speech.add_argument("--model-dir")
    speech.add_argument("--language",default="en")
    speech.set_defaults(action=transcribe)
    args=parser.parse_args()
    try:
        args.action(args)
    except (FileNotFoundError, FileExistsError, KeyError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1,f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
