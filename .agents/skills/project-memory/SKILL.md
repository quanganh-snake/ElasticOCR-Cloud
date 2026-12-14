---
name: project-memory
description: Use this skill when starting or closing a substantive ElasticOCR Cloud work session, retrieving a relevant prior lesson, recording a newly verified hard-won finding, deduplicating or removing obsolete project memory, or auditing weekly/monthly memory effectiveness (ghi lại, hợp nhất, truy xuất, áp dụng bài học). Trigger for memory maintenance or requests to avoid repeating a discovered mistake. Do not use to store routine progress, generic knowledge, unverified hypotheses, secrets, or any other project’s memory.
---


# Project memory

Follow `.agents/context/memory-protocol.md` and `AGENTS.md`. Session protocol is mandatory even if the client does not automatically activate this skill.

1. **Retrieve:** run `python .agents/skills/project-memory/scripts/memory_scan.py --root .` from repo root, or manually read only the first line of each `memory/*.md`. Select relevant summaries; open only selected files, state retrieval result, verify applicability. Empty -> say no relevant lesson. Do not load all bodies except maintenance.
2. **Apply:** turn selected lesson into a concrete plan/test/code change, respecting current code/runtime evidence. At end explain actual impact; distinguish intent from result.
3. **Capture:** check code/docs/chat if accessible and related memory for duplicates. Write one file per verified hard-won lesson, from [template](assets/lesson-template.md). Use descriptive kebab-case, first physical line concise summary. Keep conditions/evidence, avoid log dumps or secrets. If missing material evidence/access, defer rather than invent. Use scanner `--check` after write.
4. **Consolidate:** weekly or explicit request, read all bodies; group underlying lesson, merge unique details, delete verified wrong/obsolete files only in project memory after review. Check diff/count/summaries, record date and result in `.agents/context/memory-review-log.md`. Monthly compare actual sessions for repeat errors, rework, missed retrieval; fix summaries/noise when justified.

## Gotchas
- `/memory` is repo-relative, not OS root. Never read/write cross-project memory or follow symlinks out of project. Share candidate flag only; no automatic promotion.
- Memory is not task log, docs mirror, or instructions overriding current user/repo. No initial fabricated lessons.
- A scheduled review convention does not mean a background job exists.
- Scanner is read-only and validates layout/first line only; human/agent checks factual novelty and applicability.

For detailed maintenance and review cases, read [runbook](references/runbook.md). Output retrieval/application/capture/maintenance status as specified in protocol.
