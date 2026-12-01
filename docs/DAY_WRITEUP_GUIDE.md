# Day write-up guide

Use this guide for each new Advent problem so the notes stay consistent and useful for interview practice.

## Suggested structure

1. **Problem and given data**: preserve the prompt's exact inputs; label any added assumptions.
2. **Requirements**: separate functional requirements from non-functional goals. State what is out of scope.
3. **Back-of-the-envelope**: show the formula, units, and result. Include average rates, storage over retention, and peak assumptions when available.
4. **API and data model**: include only interfaces and fields needed to explain the design.
5. **High-level design**: include an architecture diagram, then explain each component's role, data ownership, and important interactions.
6. **End-to-end journeys**: walk through request and response steps for core operations (for example, create, read, update, delete); include success and relevant failure paths.
7. **Data model**: show the minimum entities/keys needed to make the design concrete.
8. **Interview Q&A file**: keep practice questions and suggested answers in a separate, clearly named file such as `INTERVIEW_QA.md`. Number questions, answer directly, and explain key trade-offs and failure cases.
9. **Scaling, reliability, and operations**: cover bottlenecks, hot keys, retries, consistency, and observability where relevant.
10. **Open questions / assumptions**: record decisions the prompt leaves unspecified.

## File layout and navigation

- Use the numbered day README for the problem, requirements, estimates, API, HLD, and request journeys.
- Put interview prompts and answers in a separate numbered Q&A file, linked from the day README.
- When useful, add a numbered `03_solution.md` for a concise, direct solution to the original prompt's core questions. Link it from the README and Q&A rather than duplicating detailed explanations.
- Keep the root README as the contents index. For each day, list the README first, then Q&A, then solution, with a short topic summary.
- Link back from the Q&A file to the design notes. Keep links relative so the repository remains portable.

## Writing and diagrams

- Keep answers concise, but retain the reasoning and the important caveats. Prefer a direct answer followed by the key reason and trade-off.
- Distinguish prompt facts from design assumptions and recommendations.
- Use Markdown tables for compact comparisons and fenced `mermaid` blocks for flows, architecture, and lifecycle diagrams. Keep diagrams readable when rendered on GitHub.
- Avoid presenting illustrative numbers as guarantees. Name units and whether storage uses decimal TB or binary TiB.
- Explain choices in terms of requirements; don't present a technology name as the design by itself.
- Prefer generally valid HTTP and distributed-systems behavior. Call out browser/proxy caching and delivery semantics where they affect correctness.

## Checklist

- [ ] The page has a descriptive title and is linked from the root README.
- [ ] Prompt inputs and additional assumptions are clearly separated.
- [ ] Every calculation includes its formula, units, and a sanity check.
- [ ] Functional and non-functional requirements are explicit.
- [ ] The HLD explains component responsibilities and how data moves between them.
- [ ] Core operations have an end-to-end request/response journey, including important failure paths.
- [ ] Q&A is in a separate numbered file, linked from both the day page and root index.
- [ ] Diagrams have labels and agree with the written request flow.
- [ ] Trade-offs, failure cases, and unresolved requirements are visible.
