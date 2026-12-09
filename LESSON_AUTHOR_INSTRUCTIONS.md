# Advent of System Design · Reusable lesson brief

Paste this brief into a new chat, followed by the day’s question context. Include the question text, answer options, supplied answers or explanations, sizing numbers, diagrams, and source links when available.

## Use Day 8 as the reference

Work in the Advent of System Design repository. Use **Day 8 · Push Notification Pipeline** as the reference for write-up structure, its light palette, the illustrated Design Doc, and packet animation. Use this brief for the current playback, timing, and layout defaults. Inspect these files first.

- `08_push_notifications/01_README.md`, `08_push_notifications/02_INTERVIEW_QA.md`, and `08_push_notifications/03_solution.md`
- `08_push_notifications/roadmap/index.html` for the working push-pipeline roadmap. Review the illustrated opening at `media/Day08-design-doc.png`, then review `media/Day08-sizing.mp4`, `media/Day08-architecture.mp4`, `media/Day08-observer.mp4`, `media/Day08-policy.mp4`, `media/Day08-priority.mp4`, and `media/Day08-sqs.mp4`. They cover the 35M-phone campaign sizing, provider handoff, the like outbox, send-time policy, urgent isolation, and SQS visibility/ACK. Inspect each at the start, during a packet move, and after the state change. Read `08_push_notifications/media/README.md` and the editable project under `08_push_notifications/video-projects/push-pipeline/`.
- `.agents/skills/advent-motion-atlas/SKILL.md` for the repository’s roadmap and animation workflow.

## Turn the supplied questions into a lesson

Extract the scenario, goals, constraints, numbers, and concepts the questions test. Preserve the supplied facts and label design assumptions. Check answer keys and calculations independently. If an answer depends on context, explain the conditions. Connect the concepts with one concrete scenario that can be followed across the lesson.

## Write the three Markdown files

Create or update the relevant `NN_topic/` folder.

1. **`01_README.md`** — Use **Problem → Functional and Non-functional Requirements → Back-of-the-envelope Sizing → High-level Design**. Put the Mermaid architecture and component responsibilities under High-level Design. Then cover APIs, data models, request paths, trade-offs, and failure handling where relevant. Link the roadmap, Q&A, and worked answers.
2. **`02_INTERVIEW_QA.md`** — Give each numbered question a direct answer and a few precise bullets. Ask the reader to trace a request, size a component, compare designs, or reason through a failure. Include the trade-off or condition that changes the answer.
3. **`03_solution.md`** — Map each supplied question to its answer and reasoning. Show the calculation steps and explain alternatives where they teach a trade-off. Use compact tables or diagrams when they make the comparison easier to scan.

Start the sizing section in the notes and roadmap card with **Given:** and list each input and unit. Separate prompt facts from assumptions and values derived in earlier steps. In the clip, show the given inputs next to the relevant formula, units, and result. If a reading uses a different input set from the exercise, label the examples separately and use the exercise inputs for its worked answers.

## Build the visual lesson as a roadmap

Use the **Day 8 Push Pipeline roadmap pattern** for the interactive layout. Make the roadmap the main entry point, with numbered stops and a focused card for each stop. Keep drag, scroll and pinch zoom, keyboard navigation, a checkpoint list, and watched progress. Use **0** to fit the route and **+** and **−** to zoom while the map is focused. Keep the lower left clear of on-map camera buttons.

- Open with a static, illustrated **Design Doc** in the style of Day 8. Show the scenario and the main system path with labeled components. Use an illustration on the opening browser slide too when the episode includes slides.
- Follow the same opening order as the design write-up. Split functional and non-functional requirements into separate stops when useful. Follow the design overview with topic-specific checkpoints.
- Use a light base with dark text and give each episode its own palette and recognizable setting. Make the main landmark large enough to read as a place. Draw the route along real edges in the scene when the setting supports it, as on the Day 9 stadium concourse. Carry the palette and materials into the slides and clips. Keep the map header to the episode title and a short topic label. Document gestures and keyboard controls in the roadmap README.

## Design the checkpoint overlay

- Use a video-first split on desktop, with at least **60% for video** and the remaining space for notes. Aim for roughly **two-thirds video and one-third notes** when the dialog can keep the text column wide enough. Widen the dialog when needed. Fit the entire portrait frame inside its pane while preserving its aspect ratio. Keep a small margin around the frame and trim excess space by adjusting the pane width and dialog size. On phones, stack the video above the notes and allow the overlay to scroll.
- Give each card a short setup and usually **three labeled steps**. Use four when the topic has four distinct parts. Start each step with a short bold label and follow it with one or two sentences that explain what happens or why it matters. Name the actor, action, and result. Leave space between steps and add context that the clip has no room to explain. Keep each card focused on a single question.
- Keep the overlay minimal with a close control, arrow-only previous and next buttons with accessible names, and one compact playback button. Put comparison links and companion write-ups in the roadmap navigation or episode index. Completion updates watched progress automatically. Omit a separate Takeaway panel and manual watched button.
- Count the static Design Doc when it opens and count each clip when playback ends. Autoplay each clip when its checkpoint opens, including when the learner moves between checkpoints. A click or tap **anywhere on the video** toggles play and pause. Keep the playback button keyboard accessible and allow replay after the clip ends. Pause immediately on close or when changing checkpoints. Use inline playback and mute autoplay as needed by the browser. Present the compact playback control without visible elapsed time, a scrubber, or a loading bar.

## Animate checkpoints like Day 8

- Storyboard the initial state, the action, and the visible result. Target **nine seconds per checkpoint clip** and keep it **under ten seconds** unless the day’s brief specifies a different duration. Use fast packet movement and hold the key result long enough to read. Split a concept across checkpoints when it cannot be explained clearly within the time limit.
- Use large text and a portrait composition like the Day 8 clips unless the episode calls for another format. Give each beat one short headline and one caption that adds context. Keep the series name, day number, playback timestamps, and progress bars out of the rendered video. Keep time units where they explain the system, such as the 600-second campaign window.
- Draw recognizable components with depth, labels, and enough spacing for packets and state changes. Keep component positions stable across comparisons. Follow one identifiable message, read, or write. Use distinct cues for requests, writes, acknowledgments, and failures. Show where a lost packet stops and which state survives.
- Choose each diagram for the question that beat answers. Use a sequence diagram for a protocol handshake, a message list for ordering, a timeline for a timeout, or an architecture view for routing. Show only the components the viewer needs for that beat. Label the operations on arrows and keep the authoritative state visible when correctness depends on it. Use service, queue, database, and provider shapes that the viewer can distinguish at phone size.
- Reveal the result when the system produces it. For example, show the commit before the sender’s acknowledgment, show delivery before a read receipt, and keep durable state visible while a device is offline. Give the viewer time to see the changed state. For sizing, keep the inputs, operation, units, and result together.
- Render and review one representative clip at phone width before exporting the set. Inspect its opening, a frame during movement, and the result. Check that readers can follow the direction and tell what changed. Fix label collisions, repeated elements, and timing that reveals a result early. Review representative frames from every final export and check that each matches its checkpoint card.
- Keep editable source under `NN_topic/video-projects/` and final checkpoint MP4s under `NN_topic/media/`. Link assets by relative path. Include the roadmap, notes, and referenced clips in a runnable static build.

## Prepare captions and thumbnails for publishing

Use this section when the brief calls for publishing assets. Read the [episode playbook](docs/EPISODE_PLAYBOOK.md) and the day's notes, then check the finished cut for each requested platform. Use the actual examples, terms, and numbers shown in that cut. The lesson notes can supply context for the hook.

### Write two ready-to-paste captions

- **YouTube.** Keep the Day 06 format. Open with “Welcome to Day NN of Advent of System Design! 🎄” and follow with a sentence that states the viewer’s problem. Include a **My Social Handles** block with the creator’s approved links. List four to seven specific topics from the video, then state what the viewer will understand by the end. Close with the series subscribe line and a few relevant hashtags. Add a lesson link if there is a public URL.
- **Instagram.** Lead with a concrete question or scenario from the clip. Name the day and topic, then explain what the demo shows in one or two sentences. End with a design question people can answer in the comments and a few relevant hashtags. Use “link in bio” only if the destination is available there.
- **Check the copy.** Match the day number, topic, examples, and claims to the finished cut for each platform. Use the links supplied by the creator or recorded in the [channel folder](channel/). Omit links without a confirmed destination. Keep the captions short enough to scan.

```text
YouTube
Welcome to Day NN of Advent of System Design! 🎄

[One sentence about the problem this video solves.]

My Social Handles
- [Platform] [Approved URL]

- [Specific topic shown in the video]
- [Another topic shown in the video]

[What the viewer will understand by the end.]
Subscribe to follow the Advent of System Design series.

#AdventOfSystemDesign #SystemDesign #[Topic]

Instagram
[Concrete question or scenario from the clip.]

Day NN of Advent of System Design · [Topic] 🎄
[One or two sentences about what the demo shows.]

[Specific design question for the comments.]

#AdventOfSystemDesign #SystemDesign #[Topic]
```

### Make the YouTube thumbnail and Instagram cover

1. **Start with the assets.** Open the episode’s recording and any supplied artwork. Use the latest approved photo and cover direction. Use a genuine closed-mouth smile from a real photo or an unaltered frame from a recording. Keep the presenter’s expression intact. Crop, frame, and match color around the portrait.
2. **Build around one idea.** Use a short, high-contrast topic title and one recognizable visual from the demo. Use [Day 2](02_rate_limiter/01_README.md) as a reference for title hierarchy and presenter framing. Give the episode its own palette. On a chat cover, align each participant’s messages to a different side so the exchange reads as a conversation.
3. **Compose for each platform.** Use a landscape 16:9 layout for YouTube. Recompose a requested Instagram Reel cover at 9:16, with the face, title, and main visual in the center area that survives the profile preview crop. Check both previews at phone size for readable text, a clear expression, and a recognizable main visual.
4. **Save the reusable source.** Put the final artwork and any episode-specific reference images in `NN_topic/media/`. Keep the editable cover project under `NN_topic/video-projects/`. Record the source photo or recording path and timestamp, the crop, title, and export steps in the project README.

Save the ready-to-paste copy as `YouTube-description.txt` and `Instagram-caption.txt` in `NN_topic/media/`. Link the finished copy and artwork from the episode index and update the root README’s day row so the publishing assets are easy to find.

## Verify and hand back

Open the built roadmap. Check chapter order, map controls, keyboard navigation, the desktop video-to-notes split, and the stacked layout on a narrow screen. Confirm that each clip autoplays, clicking or tapping the video pauses and resumes, the playback button works with the keyboard, and closing or switching checkpoints pauses the old clip. Confirm that playback completion updates watched progress.

Check every exported clip’s duration and the bundled media and write-up links. Cross-check numbers, inputs, units, and terms across the notes and animations. Update the root README’s day row and the episode index. Return links to the roadmap and all three write-ups.

## Context for this run

```text
Day and topic:
Question context, options, and given answers:
Numbers, constraints, and examples:
Source links or attachments:
Any episode-specific changes:
Publishing assets requested (YouTube, Instagram, or both):
Approved presenter photo or recording, artwork, and public links:
```
