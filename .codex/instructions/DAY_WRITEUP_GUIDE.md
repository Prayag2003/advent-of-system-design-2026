# Day write-up guide

Each day has three Markdown files in `NN_topic/`. The [daily authoring instructions](LESSON_AUTHOR_INSTRUCTIONS.md) give the repeatable workflow.

## 01_README.md · Design notes

Use this order to make the design easy to explain in an interview.

1. **Problem.** Describe the scenario and what the system must accomplish. Use a concrete example that can carry through the write-up.
2. **Requirements.** Separate functional behavior from non-functional goals. Quantify non-functional targets where the prompt or calculations support them. Label illustrative targets and keep product rules, such as a hold duration, with functional behavior.
3. **Back of the envelope.** Start with **Given:**. List inputs and units, then show the formulas, conversions, and results. Distinguish averages, peaks, and estimates. Identify what the prompt leaves unspecified.
4. **High-level design.** Put the Mermaid architecture diagram here. Name component responsibilities, data ownership, and the boundaries where requests or events cross services.
5. **API and data model.** Sketch the interfaces, keys, and state transitions needed to explain the design. Include constraints or atomic operations when correctness depends on them.
6. **Request paths and trade-offs.** Walk through a successful request and the failures that matter. Explain behavior on retries, concurrency, or dependency failure where relevant. Record open questions without inventing requirements for the prompt.

## 02_INTERVIEW_QA.md · Interview questions

Number the questions. Give a direct answer and a few points that explain the reasoning. Mix sizing, request tracing, comparisons, and failure cases as the day calls for. State the condition that could change the answer.

## 03_solution.md · Core answers

Map each answer to the corresponding original question, using the supplied order. Include the answer choice when the prompt gives one. Show calculations and why alternatives fail where useful. Keep follow-up interview material in the Q&A.

## Indexing

Cross-link the three files with relative paths. Keep one root README row per day, with the three links in this order.

~~~markdown
| NN | Topic: short description | [Design notes](../../docs/NN_topic/01_README.md) | [Interview questions](../../docs/NN_topic/02_INTERVIEW_QA.md) | [Core answers](../../docs/NN_topic/03_solution.md) |
~~~

Link any requested slides, roadmaps, or media from the day's design notes. Use the [episode playbook](EPISODE_PLAYBOOK.md) for that work.

## Review before handing back

- [ ] Given facts, assumptions, and estimates are distinct. Units and calculations agree across all three files.
- [ ] The diagram matches the written request flow and shows the authoritative state where applicable.
- [ ] The Q&A includes the trade-offs or failure cases that change the design.
- [ ] The worked answers cover the original questions in order.
- [ ] The three write-ups link to one another. The root index row has exactly three links and they resolve.
