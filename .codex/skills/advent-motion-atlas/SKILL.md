---
name: advent-motion-atlas
description: Build or revise interactive lesson maps and short animated system diagrams for the Advent of System Design repository. Use for a separate canvas roadmap, embedded checkpoint clips, or original motion explainers like the Day 3 Cache Atlas. For a narrated recording edit by itself, use hyperframes-reel.
---

# Advent Motion Atlas

Read the current episode's design notes before drawing its system. Use the [write-up guide](../../instructions/DAY_WRITEUP_GUIDE.md) and the Day 3 [atlas](../../../03_caching/roadmap/README.md) as references. Keep the existing interactive lesson available when building a separate map or alternative presentation.

## Write each checkpoint

- Start the route with the problem and why the system needs this component. Give the viewer one concrete consequence, such as reduced database load or a faster repeat read.
- Give each later card a short setup, two or three points under **What happens**, and a takeaway that adds the trade-off. Use an ordered list for a flow. Name the actor, direction, and trigger in each point. For example: store the update in cache, acknowledge it, then flush it to the database.
- Follow one object through the scene. Reveal the next branch, packet, or state change when it matters. When comparing patterns, keep the component positions stable so the difference in flow is visible. Show a failure at the correct point relative to acknowledgment and durable commit.
- If the user gives motion references, inspect public playback when available. Borrow techniques such as pacing, camera motion, visible packets, or changing one object in place. Draw original objects and use the series's own topic and wording.

## Build the map and clips

- Use a canvas for the terrain, path, and mini-map. Use native HTML buttons for checkpoint pins and controls, and a labeled dialog with a native video player. Draw the path and place pins from the same world coordinates. Keep user controls in screen space when the camera pans or zooms.
- Support mouse drag, scroll zoom, touch pan and pinch, a fit control, and a checkpoint list. Pause video when the viewer returns to the map. Count a checkpoint as watched on playback completion; tolerate storage being unavailable. Keep all clips playable in the normal entry point using relative episode paths.
- Put editable animation sources under the episode's `video-projects/` and MP4 exports under `media/`. Use the repo [HyperFrames reel workflow](../hyperframes-reel/SKILL.md) for video work. For animation without footage, use the [Day 3 strategy project](../../../03_caching/video-projects/day-03-strategy-clips/README.md) for a deterministic timeline and individual clip exports. Reuse clips by path where practical.
- For short learning routes, use the user's runtime target. The Day 3 example has eight clips and 2 minutes 26 seconds of playback. Each clip can also be played on its own.

## Review and index

Review representative frames at phone size. Check packet direction, readable labels, and the state at each beat. Check MP4 duration, dimensions, and audio as applicable. In the map, check navigation, pan/zoom, per-card text, video playback, and visible watched progress. Update the root and episode indexes when adding deliverables, and link the editable project and local exports from the episode.
