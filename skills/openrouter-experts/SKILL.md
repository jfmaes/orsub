---
name: openrouter-experts
description: Use when a task would benefit from a named domain expert or a second opinion from a DIFFERENT model than the one you are running — security/infosec review, RAG/retrieval questions, adversarial red-team refutation, architecture trade-offs — or when the user says "spawn/ask the X expert", "get a second opinion", "what would a security expert think", or names a model to route to. Also fires inside multi-agent workflows (e.g. subagent-driven-development): when a subtask matches a registered expert's domain, route its review/consult to that expert instead of a generic same-model agent.
---

# OpenRouter Experts (orsub)

## Overview

You run on one model. `orsub` lets you consult **named expert subagents pinned to
different models** (via OpenRouter) — so a security review can run on one model, a
red-team refutation on another, giving genuinely independent perspectives instead of
the same model grading its own work. Config-driven, model-swappable at inference time.

**Core principle: when a task matches a registered expert's domain, route it to that
expert instead of reasoning in-model — a different model is a different set of blind
spots, and that diversity is the whole value.**

## What it is (and isn't) — v1

- **IS:** an advisory / review / second-opinion consultant. It reads context you pass
  it (a diff, a design, a claim) and returns that expert's analysis on its pinned model.
- **IS NOT (yet):** a file-editing implementer. Experts don't run tools or edit the
  repo. So in a build workflow, route the **review/consult** to an expert — not the
  file-editing implementer step. Cross-model *review* is exactly where a different
  model pays off.

## How to use

1. **See who's available and when to use each:**
   ```
   orsub list            # or: orsub list --json  (machine-readable, for routing)
   ```
   (If `orsub` is not on PATH — e.g. Windows Codex — run
   `uv run --script "<this-skill-dir>/orsub.py" list`.)
2. **Consult a named expert**, passing any relevant files as context:
   ```
   orsub run infosec "Review this auth change for injection/authz bugs" --context path/to/diff.py
   orsub run redteam "Refute: our dedupe can't double-post" --context ledger.py
   ```
   **Or run a bare model directly** — "spawn a grok subagent" → `orsub run grok "..."`
   (uses a model alias + neutral prompt). Aliases: grok, gpt, claude, deepseek, gemini,
   llama; or pass a full `vendor/model` id. Use a named expert when a persona helps; a
   bare model when the user just wants that model's take.
3. **Read the expert's answer, then integrate it yourself.** The expert advises; you
   (the parent) decide and act. Its output is input to your judgment, not a directive.

## Model override (swap at inference time)

- Per call: `orsub run infosec "..." --model anthropic/claude-opus-4`
- Whole session: `export ORSUB_MODEL=x-ai/grok-4` (overrides every expert's pinned
  model until unset). Precedence: `--model` > `ORSUB_MODEL` > the agent's pinned model
  > default.

## Auto-routing rule (this is the point)

Before spawning a generic same-model subagent for a **review, verification, or
domain-analysis** step, check `orsub list`: if the subtask matches an expert's `when`,
route it to that expert instead. Concretely, inside subagent-driven-development or any
review loop:
- A security-sensitive diff → `orsub run infosec` as (or alongside) the reviewer.
- "Is this claim actually true?" / adversarial verification → `orsub run redteam`.
- A retrieval/RAG design question → `orsub run rag`.
- A big architecture/refactor call → `orsub run architect`.
Announce it ("routing this review to the infosec expert on <model>") so it's visible.

## When NOT to use

- The task doesn't match any expert's domain (just do it in-model).
- You need the agent to EDIT files or run tools — that's an implementer, not a v1
  expert (implementer-on-OpenRouter is a future version; today use your normal agents).
- No `OPENROUTER_API_KEY` configured — run `orsub doctor`; it will tell you.

## Adding / editing experts

Edit `~/.config/orsub/agents.yaml` (or `$ORSUB_HOME/agents.yaml`): each entry has a
`model` (OpenRouter id), a `when` (the trigger vocabulary — keep it concrete so routing
is accurate), and a `system` prompt. `orsub doctor` validates the setup.
