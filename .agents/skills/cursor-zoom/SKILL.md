---
name: cursor-zoom
description: Add cursor-guided zooms in post-production to existing screen recordings, tutorials, and Advent episode edits. Use when a viewer should see a close-up of the region the presenter points to.
---

# Cursor-guided zoom edits

Use the original recording as the edit source. Add close-ups in the edit timeline, keeping the existing narration, timing, and framing outside the selected moments.

## Pick the cues

1. Inspect the original recording at source resolution. Use the visible cursor or a timestamped pointer track to locate an intentional pause, click, or highlight. Check nearby frames and the narration to identify the whole object the cursor is indicating. For a diagram, include the relevant nodes and arrow. For code, include the lines needed to follow the explanation.
2. Write editable cues under the episode’s `video-projects/` directory. Record source-time start, full-zoom, hold-end, and return times in seconds, plus the target bounds in source pixels. Derive bounds from the source frame before any layout crop or scaling. Use a short eased move, hold through the explanation, then ease back or cut at the next scene change.
3. If the pointer is absent from the footage and a pointer track is unavailable, use an editor-supplied timestamp or region. Ask for a cue when the intended target cannot be established from the footage or narration.

## Frame and render

- Choose the least zoom that makes the target readable. Fit the full target with padding, preserve the aspect ratio, and clamp the crop to the source screen bounds. If the pointer sits at an edge, shift the crop inward. Keep the crop steady during the hold and add a new keyframe only when the focus changes.
- For a screen-and-camera layout, zoom the screen layer and keep the presenter in place. Use the existing project’s keyframe or crop mechanism. For a new Advent edit, follow the [HyperFrames reel workflow](../hyperframes-reel/SKILL.md) and composite from the original frames to preserve text clarity.
- Review the entry, hold, and exit at the intended viewing size. Check that the pointer and the referenced content stay visible, adjacent scenes retain their framing, and the original audio remains in sync. Keep the cue list beside the editable project and save the rendered edit under the episode’s `media/` directory.
