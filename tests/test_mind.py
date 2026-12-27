"""Which host gets each question, and what happens when the first one is out of requests."""
import json

import httpx

from saboot.agent import mind as M

FORM = json.dumps(dict(d=False, i="new_problem", p="damaged", w="refund", x="none", c="not_asked", q="nothing"))


def asked(monkeypatch, first, limited=()):
    monkeypatch.setattr(M, "secret", lambda name: name)
    seen = []
    def answer(r):
        body = json.loads(r.content); seen.append((r.url.host, r.headers["authorization"], body))
        if r.url.host in limited: return httpx.Response(429, headers={"retry-after": "30"})
        return httpx.Response(200, json={"choices": [{"message": {"content": FORM}}]})
    m = M.Mind(first=first, client=httpx.Client(transport=httpx.MockTransport(answer)))
    return m, m.ask("बताइए", "केटल टूटा आया है"), seen


def test_nvidia_is_used_only_when_chosen(monkeypatch):
    for first in ("gpt-oss", "qwen"):
        m, _, seen = asked(monkeypatch, first, limited=("api.groq.com",))
        assert M.NVIDIA not in m.order and {s[0] for s in seen} == {"api.groq.com"}


def test_the_key_decides_when_nothing_is_chosen(monkeypatch):
    monkeypatch.delenv("SABOOT_LLM", raising=False)
    for key, first in (("", "openai/gpt-oss-120b"), ("k", M.NVIDIA)):
        monkeypatch.setattr(M, "secret", lambda name: key); assert M.Mind(client=httpx.Client()).order[0] == first


def test_nvidia_gets_its_own_key_and_settings(monkeypatch):
    _, (move, label, _, _), [(host, key, body)] = asked(monkeypatch, "nvidia")
    assert host == "integrate.api.nvidia.com" and key == "Bearer NVIDIA_API_KEY" and label == M.LABELS[M.NVIDIA]
    assert "reasoning_effort" not in body and body["chat_template_kwargs"] == {"enable_thinking": False} and move["problem"] == "damaged"


def test_groq_takes_over_when_nvidia_is_out_of_requests(monkeypatch):
    m, (_, label, _, skipped), seen = asked(monkeypatch, "nvidia", limited=("integrate.api.nvidia.com",))
    assert [s[:2] for s in seen] == [("integrate.api.nvidia.com", "Bearer NVIDIA_API_KEY"), ("api.groq.com", "Bearer GROQ_API_KEY")]
    assert label == "gpt-oss-120b" and seen[1][2]["reasoning_effort"] == "low" and "rate limit" in skipped[0]
    m.ask("बताइए", "हाँ"); assert len(seen) == 3  # NVIDIA is left alone until its wait is over


def test_a_busy_service_gets_two_quick_tries_before_the_backup(monkeypatch):
    monkeypatch.setattr(M, "secret", lambda name: name); monkeypatch.setattr(M.time, "sleep", lambda s: None)
    monkeypatch.delenv("SABOOT_LLM", raising=False)
    for refusals, tries in ((2, 3), (3, 3)):
        seen = []
        def answer(r):
            seen.append(r.url.host)
            return httpx.Response(429) if len(seen) <= refusals else httpx.Response(200, json={"choices": [{"message": {"content": FORM}}]})
        m = M.Mind(client=httpx.Client(transport=httpx.MockTransport(answer))); move, *_ = m.ask("बताइए", "केटल टूटा आया है")
        assert move and seen.count(seen[0]) == tries and len(seen) == refusals + 1
