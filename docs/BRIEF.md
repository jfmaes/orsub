# orsub — project brief

<!-- Canonical cross-project registry source (2026-07-09 plan §4.2).
     The KEY: value lines above the --- are lifted verbatim into the
     generated ~/projects/CLAUDE.md by projects-registry-gen. Keep each
     on ONE line, compact. Update when purpose/provides/claims change
     (retro-skill checklist). Body below --- is free-form. -->

PURPOSE: One-file Python CLI + skill giving any local agent named cross-model expert subagents via OpenRouter (security review, red-team refutation, RAG, architecture) at zero context cost until invoked.
PROVIDES: `orsub run <expert> "<task>" --context <files>` second opinions from different models.
CONSUMES: OpenRouter API (spends credits).
CLAIMS: ~/.config/orsub.
CONFIDENTIALITY: personal.
HOOKS: LAW — explicit user invocation only (Claude + Codex bootloaders now agree, 2026-07-10); spend guardrail is prose-only (no budget/confirm flag in the tool — v2 candidate); repo vs installed SKILL.md copies can drift.

---

## Audit snapshot (2026-07-09, frozen)

STATUS: active — git repo, single initial commit 2026-07-08 (yesterday), working tree clean
RAGNAROK: none — no RAGNAROK references anywhere in the repo
BRIEF: orsub is a one-file Python CLI plus bundled Agent Skill that gives any local agent (Claude Code, Codex, shell) named expert subagents pinned to different models via OpenRouter — cross-model second opinions for security review, red-team refutation, and domain analysis, at zero context cost until invoked. It is brand new (single commit 2026-07-08), clean, tested (18 pytest tests), and already wired into the user's global setup: the openrouter-experts skill is installed globally and ~/.claude/CLAUDE.md contains a hard rule that orsub must never be invoked without explicit user request because it spends OpenRouter credits. It has no dependencies on sibling projects; siblings consume it as shared infrastructure for review/verification steps. Watch items: committed __pycache__, README/SKILL.md duplication that can drift, and v1 scope limited to advisory experts (no tool-using implementers until v2).
PAIN: Committed __pycache__/ directory in the repo root and no .gitignore evident — build artifact pollution. | Duplication risk: SKILL.md content largely mirrors README.md; two copies (repo skills/ vs installed ~/.claude/skills/) can drift after edits. | No CLAUDE.md/AGENTS.md in the repo itself for agents working ON the codebase (tests exist — 18 per README — but no agent-facing dev doc). | Global CLAUDE.md law forbids proactive invocation while SKILL.md's description encourages auto-routing — deliberate tension, but easy for an agent to get wrong; spend guardrails live only in a prose rule, not in the tool (no budget/confirm flag).
CONNECTIONS: No cross-project references found in the repo (rg for sibling project names returned nothing). ;; Inbound: /home/jenkins/.claude/CLAUDE.md references orsub with a hard cost-control rule (never invoke unless explicitly asked) — orsub is global infrastructure consumed by all sibling projects rather than depending on any. ;; Potential synergy: SKILL.md's redteam expert and adversarial-refutation use case aligns with deep-research/verification workflows and review steps in ultimate-agentic-workflow / superpowers subagent-driven-development (explicitly named in SKILL.md).
