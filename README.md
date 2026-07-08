# orsub — named expert subagents, routed through OpenRouter

Consult **named expert subagents pinned to different models** from inside Claude Code,
Codex, or any shell. A security review runs on one model, a red-team refutation on
another — independent perspectives instead of one model grading its own work.
Config-driven, model-swappable at inference time, and auto-invocable from agent workflows.

## Why
Native Claude Code / Codex subagents run on the *same* model family — you can't point one
at Grok or DeepSeek. `orsub` bridges to any OpenAI-compatible provider (OpenRouter today),
so other models become named experts your agent (or you) can consult on demand, at **zero
context cost until invoked** (unlike an always-on MCP server).

## Install
Requires [`uv`](https://docs.astral.sh/uv/) (handles the one dependency via PEP-723 inline
metadata — no venv to manage).
```bash
git clone https://github.com/jfmaes/orsub && cd orsub
# put a wrapper on your PATH:
printf '#!/usr/bin/env bash\nexec uv run --script "%s/orsub.py" "$@"\n' "$PWD" > ~/.local/bin/orsub
chmod +x ~/.local/bin/orsub
```

## Setup
1. `mkdir -p ~/.config/orsub && cp agents.example.yaml ~/.config/orsub/agents.yaml` — edit the experts.
2. Add your key to `~/.config/orsub/secrets.env` (chmod 600): `OPENROUTER_API_KEY=sk-or-...`
   (or export it in your env).
3. `orsub doctor` — everything should PASS.

## Use
```bash
orsub list                                             # who exists + when to use each
orsub run infosec "Review this auth change" --context diff.py
orsub run redteam "Refute: this dedupe can't double-post" --context ledger.py
orsub run grok "give me your take on this design"      # bare model, neutral prompt
```

## Swap the model at inference time
Precedence: `--model` > `$ORSUB_MODEL` (whole session) > agent's pinned model > `default_model`.
```bash
orsub run infosec "..." --model anthropic/claude-opus-4    # one call
export ORSUB_MODEL=x-ai/grok-4                             # whole session
```
`orsub run <name>` accepts a registered expert, a model alias (grok/gpt/claude/…), or a
bare `vendor/model` id — so "spawn a grok subagent" maps to `orsub run grok "..."`.

## Optional: auto-routing in Claude Code / Codex
`skills/openrouter-experts/` is a bundled [Agent Skill](https://agentskills.io) — copy it
into `~/.claude/skills/` or `~/.codex/skills/`. Its description tells the orchestrator to
route a matching **review / verification / domain-analysis** subtask to the right expert
(via `orsub run …`) instead of a generic same-model agent. Add a one-line routing note to
your `CLAUDE.md` / `AGENTS.md` to make it fire inside multi-agent workflows.

## Scope (v1)
Experts are **advisory / review consultants** — they read the context you pass and return
analysis on their pinned model. They do **not** edit files or run tools, so route the
*review/consult*, not a file-editing implementer step, to an expert. Cross-model *review*
is exactly where a different model pays off (different blind spots).

- **v1.1 (designed):** an additional provider pointing at any OpenAI-compatible gateway.
- **v2 (future):** tool-using expert *implementers* (needs an agent loop).

## Dev
`uv run pytest -q` — 18 tests (model precedence, ad-hoc/alias resolution, message
building, provider call, CLI paths). `orsub.py` is the whole tool (one file).

## License
MIT — see [LICENSE](LICENSE).
