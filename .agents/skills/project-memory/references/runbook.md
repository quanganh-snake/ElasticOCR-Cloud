# Memory review cases

Capture only if all are satisfied: new, verified, costly to rediscover, actionable, not already in accessible code/docs/chat/memory, safe to persist. If a fact already documented in code or docs, improve that source if needed instead of duplicating. A hypothetical nested virtualization fix belongs in docs/plan until tested, not memory.

Weekly: run scanner, read lesson bodies, map root cause + applicability, compare current versions/evidence, propose merge/delete, inspect `git status --short` and `git diff -- memory/` if Git exists, preserve concurrent user edits. After authorized changes run scanner `--check`, count lessons, read each summary, update review log with reasons; don't delete outside memory. If no changes, record actual review only. If file has conflicting evidence, flag unresolved rather than presenting a false canonical lesson.

Monthly: sample sessions with retrieval; assess observed prevention of repeated errors, rework steps/time if recorded, relevant lesson missed, irrelevant retrieval. Without comparison evidence say inconclusive. No automatic scheduled execution is bundled.

Example (hypothetical, not a stored lesson): a reproducible create timeout resulted in duplicate VM because controller retried before reconcile. If validated and not documented elsewhere, capture conditions, evidence, and reconcile-before-retry check; consolidate later duplicate timeout lesson under same cause. Next relevant task add a test for unknown outcome. Do not copy this hypothetical example into memory.
