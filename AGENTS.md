# Advent of System Design project instructions

Work in `/Users/prayagbhatt/Desktop/dev/advent-of-system-design-2026`, the canonical home for the series. Before editing a lesson, read the root [README](README.md), the [day write-up guide](.codex/instructions/DAY_WRITEUP_GUIDE.md), and the relevant day folder if it exists.

## Daily lesson

Follow the [daily authoring instructions](.codex/instructions/LESSON_AUTHOR_INSTRUCTIONS.md). Create or update these three Markdown files in `NN_topic/`.

1. `01_README.md` for design notes.
2. `02_INTERVIEW_QA.md` for interview questions and answers.
3. `03_solution.md` for the worked answers to the original prompt.

Add or update one root README row with those three links in order. Use relative links and keep supplemental assets discoverable from the day's design notes.

## Requested episode assets

Follow the [episode playbook](.codex/instructions/EPISODE_PLAYBOOK.md) when the user explicitly requests slides, a roadmap, a video edit, cover artwork, or publishing copy. Use the [Advent Motion Atlas skill](.codex/skills/advent-motion-atlas/SKILL.md) for roadmaps and the repo-scoped `.codex/skills/hyperframes-reel/SKILL.md` for narrated edits. Keep source and exports under the day's `media/` directory and editable projects under `video-projects/`. Reuse the original footage by relative path. Keep reusable workflow instructions and scripts in `.codex/skills/` and channel-level copy in `channel/`.

Use the [cursor-zoom skill](.codex/skills/cursor-zoom/SKILL.md) for close-ups guided by the mouse pointer in existing recordings.

Autoplay the active video when any slide or checkpoint opens, including direct links and next or previous navigation. Verify muted, inline autoplay and the play, pause, and replay controls in the packaged build.

### Defaults for slides and recording scripts

- Start slides and narration with the design problem, functional requirements, non-functional requirements, and back-of-the-envelope calculations before the architecture. Target 4–5 minutes for daily recording scripts unless the brief gives a different duration. Write quantities as numerals with separators and units, such as **86,400 seconds** and **50 KB**. Estimate runtime using the spoken expansion of the numerals.
- Write recording scripts as connected speech for a first-time viewer. Include the topic transitions in the spoken text, such as “Let’s jump into the functional requirements” and “Now let’s discuss the non-functional requirements.” Introduce technical terms through the example, and put editing directions outside the lines the presenter reads.
- Use topic titles and explanatory notes in the right-hand slide pane. Keep prompt numbers and choice letters such as Q1 and Q2 in the worked answers. Use Previous, Next, and keyboard navigation for slide decks. Reserve checkpoint lists for roadmaps.
- Show concrete payload fields and example values both in the script and in the animation. Keep inputs visible as the system changes them, then show the resulting state. Give the day's central algorithm enough space to explain how it works, what happens in a conflict or retry, and why the result is correct. Fold repeated recap material into the narration.
- Use a distinct theme and study the repo's [motion references](.codex/instructions/MOTION_REFERENCES.md) when shaping lesson clips. Animate the state change that the narration describes. Use camera movement, depth, or effects where they help viewers follow it.
- In fullscreen, use the full viewport and dock the controls against the bottom edge. Give the visual all the space available after the header and controls. Keep the complete clip visible at its original aspect ratio. Check the rendered picture and controls on a laptop, in fullscreen, and at phone width.

## Instruction index

See [the instruction index](.codex/README.md) for the guides, motion references, and skills.
