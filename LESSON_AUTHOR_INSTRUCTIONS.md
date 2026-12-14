# Advent of System Design · Daily authoring instructions

Use this brief with the day's prompt. A daily lesson consists of three Markdown files and one row in the root README.

## Read the prompt

1. Open the repository [README](README.md), the [day write-up guide](docs/DAY_WRITEUP_GUIDE.md), and the current day's folder if one exists. [Day 8](08_push_notifications/01_README.md) is a reference for the write-up structure.
2. Pull out the scenario, requirements, questions, answer options, given answers, and sizing inputs. Preserve the supplied facts and source links. Check the arithmetic and answer key. Label design assumptions and explain when an answer depends on them.
3. Use one concrete scenario and consistent names across all three files. Add relevant follow-up topics when they explain a design decision or failure mode.

## Write the three files

| File | What it contains |
| --- | --- |
| `NN_topic/01_README.md` | Problem, functional and non-functional requirements, **Back of the envelope**, and high-level design, in that order. Put the Mermaid diagram and component responsibilities under high-level design. Add API and data model sketches, request paths, and relevant failure cases or trade-offs. |
| `NN_topic/02_INTERVIEW_QA.md` | Numbered interview questions. Give a direct answer with a few points about the reasoning, trade-off, or condition that changes it. Include request tracing, sizing, or failure scenarios where relevant. |
| `NN_topic/03_solution.md` | Worked answers in the order of the original questions. Include answer choices where supplied, show the calculation steps, and explain why alternatives fail when that teaches something. |

Begin **Back of the envelope** with **Given:** and list the inputs and units. Use supported figures in the non-functional requirements. Label assumptions and derived values. If a source uses a different example, keep its numbers separate from the exercise's worked answer.

## Check and index

- Cross-link the three write-ups. Check that the diagrams, request paths, examples, units, and conclusions agree.
- Add or update the day row in the root README with **Design notes**, **Interview questions**, and **Core answers**, in that order.
- Return links to the three write-ups. For explicitly requested episode assets, follow the typography and publishing-copy conventions in the [episode playbook](.claude/EPISODE_PLAYBOOK.md). Keep publishing-copy files in the episode's `media/` directory, but do not add YouTube-description links to lesson READMEs.

## Publishing-copy quality check

- When a YouTube description is requested, include a `Chapters` block with `00:00` as the first line and ascending `MM:SS` timestamps that match the actual recording or final published cut. Use at least three chapters, keep chapter titles tied to visible or narrated topic changes, and do not guess from clip names alone.
- Verify every timestamp against the episode media before saving `media/YouTube-description.txt`. Keep the description paste-ready with the approved social links, the verified design-notes URL, topic bullets, subscribe line, and tags.
- If the source recording and final upload differ, use the final upload when it is available and note the source used in the episode media README. Recheck timestamps after any re-edit.

## Context for this run

~~~text
Day and topic:
Prompt and questions, including options and given answers:
Numbers, constraints, and examples:
Source links or attachments:
~~~
