import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["JARVIS_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ.pop("ANTHROPIC_API_KEY", None)   # garante o modo degradado
os.environ["USER_NAME"] = "senhor"

import server
from fastapi.testclient import TestClient


class FakeBrain:
    """Substitui o Claude por um roteiro fixo, para exercitar o servidor todo."""
    available = True

    def __init__(self, script): self.script, self.seen = script, []

    async def stream_voice_reply(self, history, memories=None):
        self.seen.append((history[-1]["content"], list(memories or [])))
        for chunk in self.script:      # em pedaços, como o streaming real
            yield chunk

    async def research(self, topic):
        from brain import Reply
        return Reply(f"# Pesquisa sobre {topic}", "claude-opus-5")


def talk(script, text, trailing=0):
    """Manda uma fala e devolve as mensagens recebidas.

    O servidor emite ...->reply->speak e SÓ ENTÃO as mensagens de ação, então o
    'speak' não encerra o turno: 'trailing' diz quantas mensagens de ação ainda
    esperar depois dele (RESEARCH emite duas: started e done).
    """
    server.brain = fake = FakeBrain(script)
    out = []
    with TestClient(server.app) as c, c.websocket_connect("/ws") as ws:
        assert ws.receive_json()["type"] == "ready"
        ws.send_json({"type": "transcript", "text": text})
        while True:
            msg = ws.receive_json()
            out.append(msg)
            if msg["type"] == "speak":
                break
        for _ in range(trailing):
            out.append(ws.receive_json())
    return out, fake


def kinds(msgs): return [m["type"] for m in msgs]


def test_plain_conversation_round_trip():
    msgs, _ = talk(["Tudo ", "nos conformes, senhor."], "como você está")
    assert kinds(msgs)[:2] == ["thinking", "delta"]
    reply = next(m for m in msgs if m["type"] == "reply")
    assert reply["text"] == "Tudo nos conformes, senhor."
    # Sem Fish Audio configurado, o navegador é quem fala.
    assert next(m for m in msgs if m["type"] == "speak")["text"] == reply["text"]


def test_action_tag_is_executed_and_never_spoken():
    msgs, _ = talk(["Memorizado.\n", "[ACTION:REMEMBER] gosto de chá verde"],
                   "lembre disso", trailing=1)
    reply = next(m for m in msgs if m["type"] == "reply")
    assert reply["text"] == "Memorizado."          # etiqueta não vira fala
    act = next(m for m in msgs if m["type"] == "action")
    assert act["name"] == "REMEMBER" and act["status"] == "done"
    # E o fato ficou realmente gravado na memória.
    assert server.memory.recall("chá")[0].content == "gosto de chá verde"


def test_memory_is_fed_back_into_the_prompt():
    server.memory.remember("o carro do usuário é um Fusca azul")
    _, fake = talk(["Certo."], "de que cor é meu carro")
    _, memories = fake.seen[0]
    assert any("Fusca" in m for m in memories), memories


def test_failing_action_reports_error_without_dropping_the_turn():
    msgs, _ = talk(["Construindo.\n", "[ACTION:BUILD] um app"], "construa um app", trailing=1)
    assert next(m for m in msgs if m["type"] == "reply")["text"] == "Construindo."
    act = next(m for m in msgs if m["type"] == "action")
    assert act["status"] == "error" and "BUILD" in act["result"]


def test_research_action_uses_the_deep_model():
    msgs, _ = talk(["Pesquisando.\n", "[ACTION:RESEARCH] fusão nuclear"],
                   "pesquise fusão", trailing=2)
    done = [m for m in msgs if m["type"] == "action" and m.get("status") == "done"]
    assert done and done[0]["model"] == "claude-opus-5"
    assert "fusão nuclear" in done[0]["result"]


def test_empty_transcript_is_ignored():
    server.brain = FakeBrain(["nunca chamado"])
    with TestClient(server.app) as c, c.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "transcript", "text": "   "})
        ws.send_json({"type": "transcript", "text": "oi"})
        assert ws.receive_json()["type"] == "thinking"   # só o segundo produz turno


def test_health_reports_degraded_state():
    with TestClient(server.app) as c:
        body = c.get("/health").json()
    assert body["ok"] is True and body["tts"] == "browser"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} testes passaram")
