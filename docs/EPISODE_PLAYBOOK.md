# Advent episode playbook

Use this playbook when the user requests a roadmap, slides, a recording edit, cover artwork, or publishing copy. Daily lessons follow the three-file [day write-up guide](DAY_WRITEUP_GUIDE.md).

## Roadmaps and slides

- Number every slide title and roadmap checkpoint title in display order. Start with **1. Design Doc**, **2. Functional Requirements**, **3. Non-functional Requirements**, and **4. Back of the envelope**. Follow with high-level design and the remaining topics. Include supported figures in the non-functional requirements and label illustrative targets.
- Read the day's design notes and follow the same scenario, sizes, and request order. For a roadmap, use the [Advent Motion Atlas skill](../.agents/skills/advent-motion-atlas/SKILL.md). Use Day 8's light palette and illustrated Design Doc as a reference. Open with a static illustration of the scenario and the main system path. For requested browser slides, use the browser-native walkthrough pattern in `04_pastebin/slides/index.html` when available.
- Give each episode a distinct setting, a light base, and dark labels. Avoid green-led palettes. Let the route follow the scene's edges when that fits the setting. Treat scene artwork as an illustration and keep the actual system behavior explicit in the lesson.
- Keep drag, scroll and pinch zoom, keyboard navigation, a checkpoint list, and watched progress. Use **0** to fit and **+** and **−** to zoom when the map is focused. Keep the lower-left corner clear. Document the controls in the roadmap README.
- Use a video-first overlay. Give video at least 60% of the desktop split while retaining a readable notes column. Fit the full frame with small margins. Stack video above the notes and allow scrolling on phones. Give each checkpoint a short setup and usually three labeled steps.
- Autoplay clips on open and when moving between checkpoints. Clicking or tapping the video toggles playback. Keep one keyboard-accessible playback button with replay, previous and next arrows, and a close control. Pause on close or switch. Count the static Design Doc on open and a clip when it ends.
- Keep the static build runnable with the notes and referenced assets. Verify the route, controls, overlay, and playback at desktop and phone widths. Use relative paths so the bundle works when moved.

## Checkpoint animations

- Target nine seconds per clip and keep each under ten seconds unless the brief sets another duration. Use readable portrait framing, a short headline, and a caption that adds context. Keep series branding, playback timestamps, and progress bars out of the clip.
- Choose the diagram for the question. Use architecture for routing, a sequence diagram for an exchange, and a timeline for expiry. Draw recognizable components with depth. Keep them stable across comparisons and label the operations and authoritative state. Distinguish reads, writes, acknowledgments, and failures.
- Reveal results when they occur. For example, show the durable commit before acknowledgment, and show what state survives a lost request. Keep sizing inputs, units, formula, and result together.
- Review opening, movement, and final state at phone width. Fix overlaps and early reveals. Export to the episode's `media/` folder and retain editable animation sources under `video-projects/`.

## Narrated recordings

1. Use the repo-scoped `.agents/skills/hyperframes-reel/SKILL.md`. Inspect the original recording for dimensions, frame rate, audio, and transitions. Export directly from the original and preserve its frame rate, sound, and timing unless the brief calls for a change.
2. Crop browser chrome and unused margins. In Instagram walkthroughs, place the lesson above the presenter. For standard YouTube videos, keep landscape framing. Reuse the original footage path where practical.
3. Check duration, dimensions, frame rate, audio sync, readability, and transitions. If you copied the original audio stream, a stream hash can verify the payload.

## Thumbnails and covers

- Use the approved genuine smiling photo or an unaltered smiling frame from a recording. Preserve the presenter's expression. Crop, frame, and match color around the portrait.
- Use a short topic title and one visual from the lesson. Compose standard YouTube thumbnails at 16:9 and Instagram Reel covers at 9:16. Check the face, title, and visual in the phone and profile crops.
- Save the final artwork and episode-specific source assets under `media/`. Keep the editable cover under `video-projects/` and document the source photo or recording time, crop, and export steps.

## Publishing copy

- **YouTube.** Use the Day 6 format. Open with “Welcome to Day NN of Advent of System Design! 🎄” and state the viewer's problem. Include approved social links, four to seven topics covered in the cut, what the viewer will learn, and the series subscribe line. Add the lesson link when it has a public destination.
- **Instagram.** Lead with the viewer's problem or a concrete question. Name the day and topic, describe the demo in one or two sentences, and end with a question for the comments. Use “link in bio” when the destination is available there.
- Match the finished cut's terms, examples, and numbers. Save requested copy as `YouTube-description.txt` or `Instagram-caption.txt` under the episode's `media/` folder. Keep channel-level copy in `channel/`.

Link the requested assets from the episode's design notes. The root README row links to the three daily write-ups.
