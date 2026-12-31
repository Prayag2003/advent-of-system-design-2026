# Advent episode playbook

Use this playbook when the user requests a roadmap, slides, a recording edit, cover artwork, or publishing copy. Daily lessons follow the three-file [day write-up guide](DAY_WRITEUP_GUIDE.md).

## Roadmaps and slides

- Number every slide title and roadmap checkpoint title in display order. Start with **1. Design Doc**, **2. Functional Requirements**, **3. Non-functional Requirements**, and **4. Back of the envelope**. Follow with high-level design and the remaining topics. Include supported figures in the non-functional requirements and label illustrative targets.
- Read the day's design notes and follow the same scenario, sizes, and request order. For a roadmap, use the [Advent Motion Atlas skill](../skills/advent-motion-atlas/SKILL.md). Use Day 8's light palette and illustrated Design Doc as a reference. Open with a static illustration of the scenario and the main system path. For requested browser slides, use the browser-native walkthrough pattern in [Day 4 browser walkthrough](../../04_pastebin/slides/index.html) when available.
- Give each episode a distinct setting and a coordinated palette across the deck and clips. Prefer a light base with readable labels unless the episode calls for a different treatment. Avoid green-led palettes. Carry the same semantic colors and symbols through a sequence so viewers can recognize a request, a store, or an error at a glance. Reinforce status colors with shapes or labels. Let the route follow the scene's edges when that fits the setting. Treat scene artwork as an illustration and keep the actual system behavior explicit in the lesson.
- Keep drag, scroll and pinch zoom, keyboard navigation, a checkpoint list, and watched progress. Use **0** to fit and **+** and **−** to zoom when the map is focused. Keep the lower-left corner clear. Document the controls in the roadmap README.
- Use a video-first layout. Give the media at least 60% of the desktop split and size the stage against the space available after the header and playback controls. Keep the notes wide enough to read. On phones, stack media above the notes and allow the page to scroll. Give each checkpoint a short setup and usually three labeled steps.
- Check the rendered picture as well as the player box. Keep the whole title, diagram, and caption in view, with small margins. Avoid stretching, cropping lesson labels, or trading a top gap for a bottom gap. When a wide source leaves substantial unused space on a taller slide, recompose the source at a taller aspect ratio and distribute the content through the frame. Day 14 uses a 4:3 canvas for its side-by-side deck.
- Check the packaged deck at a typical laptop size, in fullscreen, and at phone width. Compare the actual media height with the available height and inspect the first, busiest, and final slides. Keep an eye on both edges of the media, note wrapping, control visibility, and autoplay after every navigation path.
- Match the right-hand checkpoint notes in slides, opening graphics, and rendered videos. Use the same system sans-serif for titles, labels, figures, and captions. Use size and weight to distinguish headings from body text. Match the notes pane's monospace style for code and commands. On macOS, the renderer can use the local system fonts for both.
- Autoplay the active clip in every slide deck and roadmap when a slide or checkpoint opens, including direct links and next or previous navigation. Start muted and inline so browsers can autoplay. Apply reduced-motion preferences to decorative effects and keep autoplay for the active lesson video. Pause the current clip on close or when switching slides. Clicking or tapping the video toggles playback. Keep a keyboard-accessible play, pause, and replay control available, including when the browser blocks autoplay, alongside previous and next arrows and the roadmap's close control. Count the static Design Doc on open and a clip when it ends.
- Keep the static build runnable with the notes and referenced assets. Verify the route, controls, overlay, and playback at desktop and phone widths. Use relative paths so the bundle works when moved.

## Checkpoint animations

- Target nine seconds per clip and keep each under ten seconds unless the brief sets another duration. Use framing that suits the destination, a short headline, and a caption that adds context. Use portrait framing for vertical reels and compose browser slide clips to fill the deck media area. Keep series branding, playback timestamps, and progress bars out of the clip.
- Choose the diagram for the question. Use architecture for routing, a sequence diagram for an exchange, and a timeline for expiry. Draw recognizable components with depth. Keep them stable across comparisons and label the operations and authoritative state. Distinguish reads, writes, acknowledgments, and failures.
- Reveal results when they occur. For example, show the durable commit before acknowledgment, and show what state survives a lost request. Keep sizing inputs, units, formula, and result together.
- Review opening, movement, and final state at phone width. Fix overlaps and early reveals. Export to the episode's `media/` folder and retain editable animation sources under `video-projects/`.

### Animation tools

- Consider Manim Community for staged mathematical explanations, transformations, vector diagrams, and 3D camera movement. Prototype a short scene, review the render at the final slide and phone sizes, and keep the editable scene under the episode's `video-projects/` and its export under `media/`. Install and render in an isolated environment following the [Manim quickstart](https://docs.manim.community/en/stable/tutorials/quickstart.html).
- Use Gensim for real word embeddings and similarity calculations when an episode explains semantic search, recommendations, or vector retrieval. Feed its measured results into an animation engine such as Manim. Label illustrative or projected vectors and check model licensing and download size before using a pretrained model. The [Gensim KeyedVectors guide](https://radimrehurek.com/gensim/models/keyedvectors.html) shows vector lookup and cosine similarity.
- Select the tools to fit the lesson and keep the existing slide playback and autoplay behavior. Test any new scene and its final export before including it in an episode.

### Motion direction and interaction

- **Choose a visual idea for each episode.** Use the playbook and prior decks as references for quality and behavior. Start with an object or action from the lesson, such as the checkout receipt in Day 15, and use that visual idea to shape the cover, diagrams, and motion.
- **Storyboard the motion first.** Lead with a viewer-visible event. Carry one meaningful object through the change, let the consequence land, and use transitions to connect related states. A vertical cut should recompose the scene and labels for phone framing and make sense with the sound off. Day 15 tracks a payment key through a lost reply and shows where the resulting charge was recorded.
- **Make each explanation concrete for a first-time viewer.** Define an unfamiliar term before relying on it. Follow one realistic request, event, or record with sample fields and a visible result. Show the clock or missing signal when teaching a timeout. For comparisons, put both inputs on screen and explain what matches, what differs, and what the system does next. When teaching a security boundary, label who receives each kind of data. Review the exported clip with the sound off and check that a viewer can infer the reason for each state change.
- **Stage one idea per beat.** Hold stable context in the background and use contrast, scale, or a small reveal to bring the current object forward. Group related operations into short sequences the viewer can follow. Use a recognizable symbol and a label for each role, with consistent color, spacing, and stroke weight.
- **Animate pose to pose.** Set the start, wind-up, action, contact, and settle poses before filling in the motion. Use slow-in and slow-out easing and curved paths for moving objects. Keep arrows and lifelines anchored to the correct actors so the motion preserves the diagram's meaning.
- **Give actions weight.** Stretch a fast-moving object along its path, squash it briefly on arrival, and let it settle with a small overshoot. Use a brief secondary action such as a lock click, packet trail, or ripple to clarify the outcome. Exaggerate the one state change that needs emphasis.
- **Use depth to clarify layers.** Start with overlapping planes, consistent lighting, and restrained shadows for 2D illustrations. Add 3D perspective or camera motion when volume or spatial relationships help explain the concept. Hold the shot long enough to read the system labels.
- **Light 2D diagrams, darker 3D scenes.** When an episode mixes both, use a light surface for notes and 2D diagrams. Give 3D clips a dark stage with brighter service labels and request paths so the depth reads clearly. Carry the role colors and icon shapes across both treatments.
- **Keep controls quick and familiar.** Put frequent actions close together and give them generous hit areas (Fitts's law). Keep visible choices focused (Hick's law) and group related details (Miller's law). Follow familiar playback and navigation conventions (Jakob's law). Accept harmless formatting variations in viewer input and return a consistent result (Postel's law).
- **Separate UI timing from lesson pacing.** Aim for feedback within 400 ms (Doherty threshold), with common UI transitions under 300 ms and subtler movement for repeated actions. Give instructional beats time to read and settle. Respect reduced-motion preferences for decorative UI effects.

#### Motion patterns

- **Keep a system map on screen as the stage changes.** Keep the components in place and highlight the active route as a request moves from the edge through compute to storage.
- **Demonstrate one motion rule with a matched comparison.** Use the same object, framing, and starting state in both examples so the effect of the motion reads immediately.
- **Move from a scale figure to a concrete trace.** For system design lessons, give each estimate room to read, then follow one real-looking request or event through the parts that explain that number.
- **Use small multiples for a recap.** For a lesson recap, keep card positions and scales fixed and animate one card or tightly related group at a time. Reserve the full media area for the detailed walkthrough.
- **Use one continuous world to explain layers.** Label the client cache, edge, gateway and database buffer pool as the camera moves between them. Use a stable world or map to build orientation, then move the camera or shift focus to the layer that just handled the request. Let a restrained highlight distinguish a hit from continued travel.
- **Make invisible queue behavior physical.** For a lesson on leases or retries, show a familiar packet at a specific worker, hold the failure state, and animate who gets the next attempt. Keep the silhouettes readable with or without shadows.

## Narrated recordings

1. Use the repo-scoped `.codex/skills/hyperframes-reel/SKILL.md`. Inspect the original recording for dimensions, frame rate, audio, and transitions. Export directly from the original and preserve its frame rate, sound, and timing unless the brief calls for a change.
2. Crop browser chrome and unused margins. In portrait walkthroughs, place the lesson above the presenter. Keep the original framing for landscape recordings. Reuse the original footage path where practical.
3. Check duration, dimensions, frame rate, audio sync, readability, and transitions. If you copied the original audio stream, a stream hash can verify the payload.

## Thumbnails and covers

- Use the approved genuine smiling photo or an unaltered smiling frame from a recording. Preserve the presenter's expression. Crop, frame, and match color around the portrait.
- Use a short topic title and one visual from the lesson. Compose landscape thumbnails at 16:9 and portrait video covers at 9:16. Check the face, title, and visual in the phone and profile crops.
- Save the final artwork and episode-specific source assets under `media/`. Keep the editable cover under `video-projects/` and document the source photo or recording time, crop, and export steps.

## Publishing copy

- Open with the problem and a concrete question. Name the day and topic, explain the demo and give readers a reason to try it.
- Use the lesson's numbers, terminology and technical references. Save the title, description, short caption and keywords under the episode's `media/` folder.
- Use `Landscape-description.txt` for the long description and `Portrait-caption.txt` for the short caption. Keep reusable channel copy in `channel/`.
- When requested, put relevant hashtags at the end of the copy. Keep the strongest terms in the title and opening lines.
- Verify chapter boundaries against the final recording with FFprobe. Start at `00:00` and use increasing `MM:SS` timestamps. Check links before sharing.

The root README row links only to the three daily write-ups.
