import io, json, sys, types
from pathlib import Path
import importlib.util

# load orsub.py as a module (it's a script, not a package)
_spec = importlib.util.spec_from_file_location("orsub", Path(__file__).resolve().parents[1] / "orsub.py")
orsub = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(orsub)


def test_model_precedence_cli_wins():
    a = {"model": "agent/model"}
    assert orsub.resolve_model(a, "cli/model", "env/model", "def/model") == "cli/model"

def test_model_precedence_env_over_agent():
    a = {"model": "agent/model"}
    assert orsub.resolve_model(a, None, "env/model", "def/model") == "env/model"

def test_model_precedence_agent_over_default():
    assert orsub.resolve_model({"model": "agent/model"}, None, None, "def/model") == "agent/model"

def test_model_precedence_default_last():
    assert orsub.resolve_model({}, None, None, "def/model") == "def/model"

def test_build_messages_system_includes_domain_and_context():
    a = {"system": "You are X.", "when": "security, exploits"}
    msgs = orsub.build_messages(a, "review this", [("diff.py", "print(1)")])
    assert msgs[0]["role"] == "system"
    assert "You are X." in msgs[0]["content"] and "security, exploits" in msgs[0]["content"]
    assert "review this" in msgs[1]["content"]
    assert "context: diff.py" in msgs[1]["content"] and "print(1)" in msgs[1]["content"]

def test_load_config_defaults(tmp_path):
    (tmp_path / "agents.yaml").write_text("agents:\n  infosec:\n    model: x-ai/grok-4\n")
    cfg = orsub.load_config(tmp_path / "agents.yaml")
    assert cfg["agents"]["infosec"]["model"] == "x-ai/grok-4"
    assert cfg["default_model"]  # defaulted
    assert "openrouter" in cfg["providers"]

def test_load_config_missing_raises(tmp_path):
    try:
        orsub.load_config(tmp_path / "nope.yaml")
        assert False
    except FileNotFoundError:
        pass

def test_call_provider_builds_openai_request_and_parses(monkeypatch):
    captured = {}
    class FakeResp:
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def read(self): return json.dumps({
            "choices": [{"message": {"content": "expert says hi"}}],
            "usage": {"total_tokens": 42}}).encode()
    def fake_opener(req, timeout=None):
        captured["url"] = req.full_url
        captured["auth"] = req.headers.get("Authorization")
        captured["body"] = json.loads(req.data)
        return FakeResp()
    text, usage = orsub.call_provider(
        "https://openrouter.ai/api/v1", "sk-key", "x-ai/grok-4",
        [{"role": "user", "content": "hi"}], 30, opener=fake_opener)
    assert text == "expert says hi" and usage["total_tokens"] == 42
    assert captured["url"].endswith("/chat/completions")
    assert captured["auth"] == "Bearer sk-key"
    assert captured["body"]["model"] == "x-ai/grok-4"

def test_cmd_run_end_to_end(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("ORSUB_HOME", str(tmp_path))
    (tmp_path / "agents.yaml").write_text(
        "default_model: d/m\nagents:\n  infosec:\n    model: x-ai/grok-4\n    when: security\n    system: You are sec.\n")
    (tmp_path / "secrets.env").write_text("OPENROUTER_API_KEY=sk-test\n")
    monkeypatch.setattr(orsub, "call_provider",
                        lambda *a, **k: ("VERDICT: looks fine", {"total_tokens": 5}))
    cfg = orsub.load_config()
    rc = orsub.cmd_run(cfg, "infosec", "audit this", None, [], False, 30)
    out = capsys.readouterr().out
    assert rc == 0 and "VERDICT: looks fine" in out

def test_cmd_run_unknown_agent(monkeypatch, tmp_path):
    monkeypatch.setenv("ORSUB_HOME", str(tmp_path))
    (tmp_path / "agents.yaml").write_text("agents:\n  infosec:\n    model: m\n")
    cfg = orsub.load_config()
    assert orsub.cmd_run(cfg, "ghost", "t", None, [], False, 30) == 2

def test_cmd_run_missing_key(monkeypatch, tmp_path):
    monkeypatch.setenv("ORSUB_HOME", str(tmp_path))
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    (tmp_path / "agents.yaml").write_text("agents:\n  infosec:\n    model: m\n")
    cfg = orsub.load_config()
    assert orsub.cmd_run(cfg, "infosec", "t", None, [], False, 30) == 3

def test_resolve_agent_registered():
    cfg = {"agents": {"infosec": {"model": "x-ai/grok-4"}}, "model_aliases": {}}
    assert orsub.resolve_agent(cfg, "infosec", None, None)["model"] == "x-ai/grok-4"

def test_resolve_agent_model_alias():
    cfg = {"agents": {}, "model_aliases": {"grok": "x-ai/grok-4"},
           "default_system": "neutral"}
    a = orsub.resolve_agent(cfg, "grok", None, None)
    assert a["model"] == "x-ai/grok-4" and a["system"] == "neutral"

def test_resolve_agent_bare_model_id():
    a = orsub.resolve_agent({"agents": {}}, "deepseek/deepseek-r1", None, None)
    assert a["model"] == "deepseek/deepseek-r1"

def test_resolve_agent_unknown_with_override():
    # unknown name but --model given → ad-hoc still resolves (model comes from override)
    a = orsub.resolve_agent({"agents": {}}, "whatever", "some/model", None)
    assert a is not None and a["model"] is None  # resolve_model applies the override later

def test_resolve_agent_unresolvable_returns_none():
    assert orsub.resolve_agent({"agents": {}, "model_aliases": {}}, "grok", None, None) is None

def test_cmd_run_adhoc_grok(monkeypatch, tmp_path):
    monkeypatch.setenv("ORSUB_HOME", str(tmp_path))
    (tmp_path / "agents.yaml").write_text(
        "model_aliases:\n  grok: x-ai/grok-4\nagents:\n  infosec:\n    model: m\n")
    (tmp_path / "secrets.env").write_text("OPENROUTER_API_KEY=sk\n")
    seen = {}
    def fake_call(base, key, model, *a, **k):
        seen["model"] = model
        return ("ok", {})
    monkeypatch.setattr(orsub, "call_provider", fake_call)
    cfg = orsub.load_config()
    assert orsub.cmd_run(cfg, "grok", "hi", None, [], False, 30) == 0
    assert seen["model"] == "x-ai/grok-4"  # "spawn a grok subagent" resolved to the model

def test_session_override_env(monkeypatch, tmp_path):
    monkeypatch.setenv("ORSUB_HOME", str(tmp_path))
    monkeypatch.setenv("ORSUB_MODEL", "session/override")
    (tmp_path / "agents.yaml").write_text("agents:\n  infosec:\n    model: x-ai/grok-4\n")
    (tmp_path / "secrets.env").write_text("OPENROUTER_API_KEY=sk\n")
    seen = {}
    def fake_call(base, key, model, *a, **k):
        seen["model"] = model
        return ("ok", {})
    monkeypatch.setattr(orsub, "call_provider", fake_call)
    cfg = orsub.load_config()
    assert orsub.cmd_run(cfg, "infosec", "t", None, [], False, 30) == 0
    assert seen["model"] == "session/override"  # ORSUB_MODEL beat the agent's pinned model
