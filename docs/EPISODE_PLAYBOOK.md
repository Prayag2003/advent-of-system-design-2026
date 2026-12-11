# Advent episode playbook

Use this playbook when the user requests a roadmap, slides, a recording edit, cover artwork, or publishing copy. Daily lessons follow the three-file [day write-up guide](DAY_WRITEUP_GUIDE.md).

## Roadmaps and slides

- Number every slide title and roadmap checkpoint title in display order. Start with **1. Design Doc**, **2. Functional Requirements**, **3. Non-functional Requirements**, and **4. Back of the envelope**. Follow with high-level design and the remaining topics. Include supported figures in the non-functional requirements and label illustrative targets.
- Read the day's design notes and follow the same scenario, sizes, and request order. For a roadmap, use the [Advent Motion Atlas skill](../.agents/skills/advent-motion-atlas/SKILL.md). Use Day 8's light palette and illustrated Design Doc as a reference. Open with a static illustration of the scenario and the main system path. For requested browser slides, use the browser-native walkthrough pattern in `04_pastebin/slides/index.html` when available.
- Give each episode a distinct setting, a light base, and dark labels. Avoid green-led palettes. Let the route follow the scene's edges when that fits the setting. Treat scene artwork as an illustration and keep the actual system behavior explicit in the lesson.
- Keep drag, scroll and pinch zoom, keyboard navigation, a checkpoint list, and watched progress. Use **0** to fit and **+** and **−** to zoom when the map is focused. Keep the lower-left corner clear. Document the controls in the roadmap README.
- Use a video-first overlay. Give video at least 60% of the desktop split while retaining a readable notes column. Fit the full frame with small margins. Stack video above the notes and allow scrolling on phones. Give each checkpoint a short setup and usually three labeled steps.
- Match the right-hand checkpoint notes in slides, opening graphics, and rendered videos. Use the same system sans-serif for titles, labels, figures, and captions. Use size and weight to distinguish headings from body text. Match the notes pane's monospace style for code and commands. On macOS, the renderer can use the local system fonts for both.
- Autoplay the active clip in every slide deck and roadmap when a slide or checkpoint opens, including direct links and next or previous navigation. Start muted and inline so browsers can autoplay. Apply reduced-motion preferences to decorative effects and keep autoplay for the active lesson video. Pause the current clip on close or when switching slides. Clicking or tapping the video toggles playback. Keep a keyboard-accessible play, pause, and replay control available, including when the browser blocks autoplay, alongside previous and next arrows and the roadmap's close control. Count the static Design Doc on open and a clip when it ends.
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

- **YouTube.** Follow the supplied sample's structure. Open with “Welcome to Day NN of Advent of System Design! 🎄” and state the viewer's problem. Include a **My Social Handles** block, four to seven topics from the episode, what the viewer will learn, and a series subscribe line.
- **Instagram.** Lead with the viewer's problem or a concrete question. Name the day and topic, describe the demo briefly, and close with a question for the comments. Use “link in bio” when the destination is available there.
- Use direct links for the creator's approved profiles, such as LinkedIn, Instagram, GitHub, and Chess.com, when supplied or recorded in `channel/`. Include the Day's design notes when the public URL is verified. Use plain URLs in the ready-to-paste files.
- Match the episode's terms, examples, and numbers. Save the requested descriptions as `YouTube-description.txt` and `Instagram-caption.txt` under the episode's `media/` folder. Keep reusable channel copy in `channel/`; do not add YouTube-description links to lesson READMEs.

### YouTube chapters

- Build chapters from the actual final recording or published cut, not from an imagined outline. Inspect the source with `ffprobe` and verify each boundary on the video at the nearest second.
- Start with `00:00`, use ascending `MM:SS` values, include at least three chapters, and keep each chapter long enough to be useful. Chapter titles should describe the section that begins at that timestamp.
- If only the original recording is available, use it as the source of truth and record that choice in the episode's media README. If the final upload is later re-edited, re-time the chapters before publishing.
- Keep chapters in the ready-to-paste `media/YouTube-description.txt` and run a final check for monotonic timestamps, valid duration, and links before handing off the episode.

The root README row links only to the three daily write-ups.
