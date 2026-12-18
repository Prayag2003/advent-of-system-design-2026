---
name: hyperframes-reel
description: Edit narrated screen recordings and Advent of System Design episodes for Instagram Reels using HyperFrames, or prepare the landscape video and custom thumbnail for a standard YouTube upload. Use for new episodes and revisions to existing reels or covers.
---

# HyperFrames Reel

## Talking-head footage with animated slides

Use the [narrated video workflow](README.md#talking-head-recording-with-separate-animated-slides) when the presenter reads to camera and the slide clips are separate. Follow its transcript, cue review, and render commands. Reuse the same timing plan for landscape and portrait versions of the same performance.

## Choose the platform

- **Instagram Reels:** Use the vertical 1080 × 1920 HyperFrames workflow below. Compose cover artwork separately for a portrait frame and keep the title and presenter clear in the profile preview crop.
- **Standard YouTube videos:** Use the original landscape recording when it is ready to publish. Default to 1920 × 1080 (16:9) for a 1080p recording and preserve its frame rate. Match higher native resolutions when appropriate. Check [YouTube video dimensions](https://support.google.com/youtube/answer/6375112) if the source differs.
- **YouTube thumbnails:** Compose a separate 16:9 landscape image at YouTube’s recommended 3840 × 2160. Reuse the episode title, palette, and presenter reference if requested. Reposition the text and portrait for the wider frame, then verify pixel dimensions, spelling, and legibility at thumbnail size. Save a JPG or PNG under 2 MB for mobile uploads or under 50 MB for desktop uploads. Check [YouTube’s current thumbnail guidance](https://support.google.com/youtube/answer/72431) before delivery.

## Plan the Instagram edit

- Find the original recording and inspect it with FFprobe. Review representative frames and listen to or transcribe the narration locally if needed to locate chapter boundaries. Use the author’s notes to verify terms, numbers, and architecture.
- Preserve the full recording and original playback speed by default. If the user requests a shorter edit, choose trims at natural speech boundaries and use the same cuts for video, audio, and graphics.
- Use a black 1080 × 1920 layout by default for this series, with a short hook, large clear type, full-width recording, breathing room above and below, and compact callouts. Trim side margins only when they contain padding or when the crop preserves slide text and the presenter. Put the recording first in the visual hierarchy.
- Match callouts to the topic being discussed. For architecture, show the distinct request, write, read, and event paths at their corresponding timestamps. Keep burned-in subtitles off unless requested. If requested, review the transcript and keep captions clear of the footage, callouts, and platform controls.

### Reframe slide walkthroughs

- Start with a stable crop that fits the full diagram, table, or relevant part of the screen above the presenter. Keep the presenter framing steady. Let the slide's own animation carry motion when it already guides attention.
- Add a close-up when the viewer needs to read a small formula, header, control, or result. Time the move to the narration, then hold through the whole explanation. Group related rows and controls in one frame. Return to a wider crop when surrounding context matters, ideally at a slide change or existing cut.
- Review the edit in motion at phone size. Check that each move reveals something useful, every important label remains in frame, and related shots feel continuous across cuts. For a custom screen-and-camera crop, see the editable source-time cues and direct-source renderer in the [Day 4 Instagram project](../../../04_pastebin/video-projects/day-04-instagram/README.md).

## Build and export the Instagram Reel

Use [scripts/episode.py](scripts/episode.py) for the standard episode layout. It requires Python 3, FFmpeg, FFprobe, and the local HyperFrames CLI. It uses the existing HyperFrames command if available and otherwise uses the pinned npm CLI. The recording stays local.

Write a JSON brief with this shape. Times are seconds into the recording. The first chapter starts at 0. Each chapter runs until the next chapter, and the last runs to the end. Use up to three compact cards per chapter.

```json
{
  "series": "Advent of System Design",
  "episode": "Day 02",
  "chapters": [
    {"start": 0, "title": "An opening question"},
    {"start": 18, "title": "Follow the request", "cards": [
      ["Gateway", "Routes requests"],
      ["Service", "Applies business logic"],
      ["Database", "Stores the result"]
    ]}
  ]
}
```

Run the script using its path within this skill:

```sh
python3 scripts/episode.py create recording.mov brief.json day-02-hyperframes
python3 scripts/episode.py render day-02-hyperframes day-02-instagram.mp4
```

Use `--trim-side-px` on `create` only for verified padding. The project is editable in HyperFrames. For revisions, build on the existing project and only change the requested elements. The script's render mode is for projects it scaffolded and preserves the original audio and timing. Use native HyperFrames rendering for other existing projects, or follow the same graphics-only render and direct-source FFmpeg composite if restoring screen detail.

Render text and graphics in HyperFrames, then composite them with the original footage at its frame rate using high-quality scaling. This avoids browser frame extraction softening small slide text. Export one high-quality H.264/AAC MP4 by default. Around 200 MB is a practical target for a four-to-five-minute Advent reel when the material allows it. Adjust the encode based on actual size and small-text legibility.

Check the final file's duration, dimensions, frame rate, audio sync, transitions, and readability. Keep the original recording and editable project for repeatable exports. Produce a lossless master when requested or when a downstream edit requires one. Clean up superseded renders and temporary exports after validating the replacement.
