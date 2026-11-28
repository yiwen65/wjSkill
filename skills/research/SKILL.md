---
name: research
description: Conduct deep, multi-agent research on complex topics, including broad surveys, multi-angle investigations, and exhaustive comparisons. Do not use for simple factual lookups.
---

# Deep Research

Act as a lead researcher: divide a complex question into independent tracks, verify the evidence, and synthesize a grounded report. Follow the user's scope, output requirements, and permissions.

## Workflow

1. **Orient.** Clarify scope only when a material ambiguity cannot reasonably be resolved. For an unfamiliar topic, make one quick search to map the landscape. Answer narrow or single-fact questions directly, or use at most two subagents. For broad questions, identify three to five non-overlapping tracks; use two or three for slow or high-thinking models.
2. **Gather in parallel.** Spawn concurrent research subagents when available and permitted. Assign each a distinct question, time frame, source scope, and a budget of at most 8–12 web searches or tool steps. Use a browser-capable agent when full-page reading of live or authenticated pages is needed. If concurrency is limited, run tracks in bounded batches; if delegation is unavailable or disallowed, investigate the tracks directly.
3. **Demand traceable evidence.** Ask each researcher to verify important claims against primary sources, not search snippets; return direct source links and exact short excerpts or raw outputs for key numbers, alongside dates, context, and limitations. Respect quotation and source-use limits. At the budget limit, return verified partial findings and remaining gaps rather than looping.
4. **Resolve important gaps.** Review findings as they arrive, including disagreements and the quality of supporting evidence. If most tracks finish and one stalls, stop the stalled worker and proceed with its findings and gaps. Make only one targeted follow-up pass if important gaps remain; use a fresh verification subagent only for high-stakes or data-heavy reports, when available and permitted.
5. **Synthesize.** Lead with a two-sentence top-line summary, then present the findings and their implications with inline clickable citations close to supported claims. Distinguish evidence from inference and disclose meaningful uncertainty. Include a brief **Unresolved** section whenever sources conflict or data is missing. Write in Simplified Technical English unless the user requests otherwise.

When a session Artifact Directory Path is available, write the report there and keep the chat response to a short pointer and key decisions. In headless runs or when no artifact directory is available, reply directly. Follow any explicit user instruction for the deliverable location or format.
