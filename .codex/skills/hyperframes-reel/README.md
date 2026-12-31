# HyperFrames Reel workflow

See [SKILL.md](SKILL.md) for the reusable editing workflow. The helper and base layout are in `scripts/episode.py` and `assets/reel.css`.

Start with the day's [design notes](../../../README.md#contents) and the [episode playbook](../../instructions/EPISODE_PLAYBOOK.md). Use the sample plan below with local recordings. The narrated editor uses macOS system fonts.

## Talking-head recording with separate animated slides

Use [narrated.py](scripts/narrated.py) for the Day 17 style of edit. Python with Pillow, FFmpeg, and FFprobe renders the edit locally. One centered landscape recording can produce both formats. A separate portrait recording works too. Set its source-clock offset and use `portrait-bottom` if the presenter is already positioned low in the frame.

1. Save an episode cue plan under its `video-projects/` folder. List the recordings, output paths, and slide files relative to the plan.
2. Set each scene’s `at` to the time in the original recording. Alternatively, enter an exact spoken `cue` and resolve it with a local transcript.
3. Review the cut points with `render --check`. Render a silent scene preview to check a new layout, then export both formats. The script prints chapter starts on the edited clock and validates output dimensions, frame count, and audio length.

Example cue plan stored at `NN_topic/video-projects/narrated/cues.json`:

```json
{
  "episode": {"day": "Day 18", "topic": "Collaborative Documents"},
  "sources": {
    "youtube": {"file": "../../media/take.mov", "output": "../../media/Day18-YouTube.mp4"},
    "instagram": {"file": "../../media/take.mov", "output": "../../media/Day18-Instagram.mp4"}
  },
  "end": 38.4,
  "cuts": [],
  "scenes": [
    {"id": "intro", "at": 0.5, "title": "Collaborative\nDocuments", "line": "Two people, one document."},
    {"id": "walkthrough", "cue": "let’s watch two people edit", "title": "Follow the\nedit",
      "short": "Follow the edit", "line": "Two clients send an update.", "asset": "../../media/diagram.mp4",
      "beats": [["the second edit arrives", 2.8]]}
  ]
}
```

A scene without an asset shows the presenter. PNG and JPEG assets hold still. An MP4 is paced across the narration. A beat pairs a source time or spoken phrase with the time in the animation to show at that point. Cut ranges use the original recording clock and apply to both formats. Set `end` just after the last spoken line. Set `shift` for a second recording of the same performance. For example, `shift: 1.95` means portrait time zero matches landscape time 1.95 seconds. A new take of the script needs its own timing plan.

Run from the repository root:

```sh
uv run --python 3.12 --with pillow --with faster-whisper python .codex/skills/hyperframes-reel/scripts/narrated.py transcribe PATH/TO/take.mov /tmp/episode-words.json
python3 .codex/skills/hyperframes-reel/scripts/narrated.py draft PATH/TO/cues.json /tmp/episode-words.json PATH/TO/edit-plan.json
python3 .codex/skills/hyperframes-reel/scripts/narrated.py render PATH/TO/edit-plan.json --check
python3 .codex/skills/hyperframes-reel/scripts/narrated.py render PATH/TO/edit-plan.json
```

Faster Whisper downloads its model on the first transcription. Inference runs locally. If you enter numeric source times directly, start with `render --check`. When a phrase has zero or several matches, use a longer phrase or enter the exact time. Keep editorial decisions such as restarts, pacing, and animation cue points in the plan.

Use `--scene walkthrough --work-dir /tmp/episode-preview` for a preview and `--platform youtube` for a single export. Use `--output-dir /tmp/episode-review` to save trial exports separately. Existing exports are protected unless you specify `--replace`.

For a routine Codex edit, ask “Use the narrated video workflow. The recording and slides are in Day NN. Draft the timing plan, check the cues, and render YouTube and Instagram.” The script handles the export. Use a model to review a tricky match or make editorial choices.

## AI-assisted animation

Use this workflow for a narrated explainer built from scratch. The [Day 31 countdown](../../../31_new_year_countdown/01_README.md) gives a worked example.

1. Write a spoken hook and a short outline. For each beat, record the starting state, what changes and what the viewer should see afterward. For the countdown, show midnight beside a phone reading 11:57 PM, then animate the time request and reply.
2. Use the available audio tool with an approved narrator. Record clean speech in sections. Keep the script, original takes and word timings together locally. Check numbers and names against the lesson. Time the animation to the actual speech.
3. Build each scene in the episode's `video-projects/` folder. Use a shared timeline for the narration, captions, camera moves and sound cues. Change the setting when the topic changes. Show a close-up when the viewer needs to read a value.
4. Mix effects at the relevant actions and lower the music under the voice. Use original or authorized audio. Keep private voice references, service credentials and continuation files outside Git.
5. Compose portrait and landscape versions separately. Check captions on a phone, review the opening and each scene change, and verify the exports with FFprobe and a full FFmpeg decode. For cover art, use the available image tool and check the profile crop.
