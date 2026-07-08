#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0"]
# ///
"""orsub — invoke named expert subagents routed through OpenRouter (or any
OpenAI-compatible provider), config-driven, model-swappable at inference time.

Registry: ~/.config/orsub/agents.yaml  (override dir with $ORSUB_HOME)
Secret:   OPENROUTER_API_KEY in env or ~/.config/orsub/secrets.env

Commands:
  orsub list [--json]                     what experts exist + when to use each
  orsub run <agent> "<task>" [opts]       consult an expert; prints its answer
  orsub doctor                            validate config, key, endpoint

run options:
  --model M       one-off model override (highest precedence)
  --context F     file whose contents the expert should see (repeatable)
  --json          machine-readable {agent,model,text,usage}
  --timeout S     seconds (default 300)

Model precedence (first set wins):
  --model  >  $ORSUB_MODEL (session override)  >  agent's model  >  default_model
"""
from __future__ import annotations
import argparse, json, os, sys, urllib.request, urllib.error
from pathlib import Path

try:
    import yaml
except ModuleNotFoundError:  # pragma: no cover - only when run outside uv
    sys.stderr.write("orsub: PyYAML missing — run via `uv run --script orsub.py` "
                     "or `pip install pyyaml`\n")
    raise


def home() -> Path:
    return Path(os.environ.get("ORSUB_HOME", str(Path.home() / ".config/orsub")))


def load_config(path: Path | None = None) -> dict:
    p = path or (home() / "agents.yaml")
    if not p.exists():
        raise FileNotFoundError(
            f"no orsub config at {p} — copy agents.example.yaml there and edit")
    cfg = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    cfg.setdefault("agents", {})
    cfg.setdefault("default_model", "anthropic/claude-3.7-sonnet")
    cfg.setdefault("providers", {"openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "api_key_env": "OPENROUTER_API_KEY"}})
    return cfg


def load_secret(env_name: str) -> str | None:
    if os.environ.get(env_name):
        return os.environ[env_name]
    sec = home() / "secrets.env"
    if sec.exists():
        for line in sec.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if k.strip() == env_name:
                    return v.strip()
    return None


def resolve_model(agent_cfg: dict, cli_model: str | None,
                  env_model: str | None, default_model: str) -> str:
    """First set wins: --model > $ORSUB_MODEL > agent.model > default."""
    return cli_model or env_model or agent_cfg.get("model") or default_model


def build_messages(agent_cfg: dict, task: str, context: list[tuple[str, str]]) -> list[dict]:
    """context = [(label, text), ...] appended to the user turn as fenced blocks."""
    system = agent_cfg.get("system", "You are a focused domain expert. Be concrete and honest.")
    when = agent_cfg.get("when")
    if when:
        system = f"{system}\n\nYour domain: {when}"
    user = task
    for label, text in context:
        user += f"\n\n--- context: {label} ---\n{text}"
    return [{"role": "system", "content": system},
            {"role": "user", "content": user}]


def call_provider(base_url: str, api_key: str, model: str, messages: list[dict],
                  timeout: int, opener=urllib.request.urlopen) -> tuple[str, dict]:
    body = json.dumps({"model": model, "messages": messages}).encode("utf-8")
    req = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions", data=body, method="POST",
        headers={"Authorization": f"Bearer {api_key}",
                 "Content-Type": "application/json",
                 "HTTP-Referer": "https://github.com/jfmaes",
                 "X-Title": "orsub"})
    with opener(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    text = payload["choices"][0]["message"]["content"]
    return text, payload.get("usage", {})


def _provider_for(cfg: dict) -> dict:
    # v1: single provider (openrouter). Provider abstraction kept for v1.1 (more providers).
    provs = cfg.get("providers", {})
    return provs.get("openrouter") or next(iter(provs.values()))


def cmd_list(cfg: dict, as_json: bool) -> int:
    agents = cfg.get("agents", {})
    if as_json:
        print(json.dumps({"default_model": cfg["default_model"],
                          "agents": {n: {"model": a.get("model") or cfg["default_model"],
                                          "when": a.get("when", "")}
                                     for n, a in agents.items()}}, indent=2))
        return 0
    if not agents:
        print("(no experts registered — edit " + str(home() / "agents.yaml") + ")")
        return 0
    print("orsub experts (route a matching task/review here instead of a generic agent):\n")
    for n, a in agents.items():
        print(f"  {n:<12} [{a.get('model') or cfg['default_model']}]")
        if a.get("when"):
            print(f"  {'':<12}  when: {a['when']}")
    print(f"\n  session override: export ORSUB_MODEL=<vendor/model>   per-call: --model")
    return 0


DEFAULT_SYSTEM = "You are a capable, concise expert assistant. Be direct, concrete, and honest."


def resolve_agent(cfg: dict, agent: str, cli_model: str | None, env_model: str | None) -> dict | None:
    """A registered expert, OR an ad-hoc agent from a model alias / bare model id.

    Lets `orsub run grok "..."` or `orsub run x-ai/grok-4 "..."` work with a neutral
    prompt, so a plain "spawn a grok subagent" maps cleanly — not only named experts.
    Returns the agent config dict, or None if it can't resolve a model.
    """
    agents = cfg.get("agents", {})
    if agent in agents:
        return agents[agent]
    adhoc_model = cfg.get("model_aliases", {}).get(agent) or (agent if "/" in agent else None)
    if not adhoc_model and not cli_model and not env_model:
        return None
    return {"model": adhoc_model, "system": cfg.get("default_system", DEFAULT_SYSTEM), "when": ""}


def cmd_run(cfg: dict, agent: str, task: str, cli_model: str | None,
            context_files: list[str], as_json: bool, timeout: int) -> int:
    env_model = os.environ.get("ORSUB_MODEL")
    acfg = resolve_agent(cfg, agent, cli_model, env_model)
    if acfg is None:
        aliases = ", ".join(cfg.get("model_aliases", {})) or "(none)"
        sys.stderr.write(
            f"orsub: '{agent}' is not a registered expert or known model. "
            f"Experts: {', '.join(cfg.get('agents', {})) or '(none)'} · "
            f"aliases: {aliases} · or pass a bare model id (vendor/model) or --model.\n")
        return 2
    model = resolve_model(acfg, cli_model, env_model, cfg["default_model"])
    prov = _provider_for(cfg)
    key = load_secret(prov.get("api_key_env", "OPENROUTER_API_KEY"))
    if not key:
        sys.stderr.write(
            f"orsub: missing {prov.get('api_key_env')} — put it in env or "
            f"{home()/'secrets.env'} (chmod 600)\n")
        return 3
    ctx = []
    for f in context_files:
        p = Path(f)
        if not p.exists():
            sys.stderr.write(f"orsub: context file not found: {f}\n")
            return 4
        ctx.append((p.name, p.read_text(encoding="utf-8", errors="replace")))
    messages = build_messages(acfg, task, ctx)
    try:
        text, usage = call_provider(prov["base_url"], key, model, messages, timeout)
    except urllib.error.HTTPError as e:
        sys.stderr.write(f"orsub: provider HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:400]}\n")
        return 5
    except Exception as e:  # network/timeout
        sys.stderr.write(f"orsub: provider call failed: {e}\n")
        return 5
    if as_json:
        print(json.dumps({"agent": agent, "model": model, "text": text, "usage": usage}, indent=2))
    else:
        print(text)
        if usage:
            sys.stderr.write(f"[orsub: {agent} via {model} — "
                             f"{usage.get('total_tokens','?')} tok]\n")
    return 0


def cmd_doctor(cfg: dict) -> int:
    ok = True

    def check(name, passed, hint=""):
        nonlocal ok
        print(f"{'PASS' if passed else 'FAIL'} {name}" + (f" — {hint}" if hint and not passed else ""))
        ok = ok and passed

    check("config", True, "")
    check("agents", bool(cfg.get("agents")), "no experts registered")
    prov = _provider_for(cfg)
    key = load_secret(prov.get("api_key_env", "OPENROUTER_API_KEY"))
    check("api-key", bool(key), f"set {prov.get('api_key_env')} in env or {home()/'secrets.env'}")
    print(f"  provider: {prov.get('base_url')}  ·  experts: {', '.join(cfg.get('agents', {})) or '(none)'}")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="orsub", description="named expert subagents via OpenRouter")
    sub = ap.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("list"); pl.add_argument("--json", action="store_true")
    pr = sub.add_parser("run")
    pr.add_argument("agent"); pr.add_argument("task")
    pr.add_argument("--model"); pr.add_argument("--context", action="append", default=[])
    pr.add_argument("--json", action="store_true"); pr.add_argument("--timeout", type=int, default=300)
    sub.add_parser("doctor")
    args = ap.parse_args(argv)
    cfg = load_config()
    if args.cmd == "list":
        return cmd_list(cfg, args.json)
    if args.cmd == "run":
        return cmd_run(cfg, args.agent, args.task, args.model, args.context, args.json, args.timeout)
    if args.cmd == "doctor":
        return cmd_doctor(cfg)
    return 1


if __name__ == "__main__":
    sys.exit(main())
