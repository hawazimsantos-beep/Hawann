"""JARVIS — servidor FastAPI + WebSocket.

Fluxo por turno:
  transcript do navegador -> memória relevante -> Claude (Haiku, streaming)
  -> separa fala das ações -> executa ações -> TTS -> volta pelo WebSocket.
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
import webbrowser

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

import config
from actions import Action, Registry, browse_url, is_macos, parse
from brain import Brain
from memory import Memory
from tts import build as build_tts

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("jarvis.server")

cfg = config.load()
memory = Memory(cfg.db_path)
brain = Brain(cfg)
tts = build_tts(cfg.fish_api_key)

app = FastAPI(title="JARVIS")
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(cfg.allowed_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Histórico por conexão; o servidor não guarda conversa entre sessões
# (o que deve persistir vai para a memória, explicitamente).
MAX_TURNS = 20


# ---------------------------------------------------------------- ações
registry = Registry()


def _act_remember(arg: str) -> str:
    if not arg.strip():
        return "nada para lembrar"
    memory.remember(arg)
    return f"memorizado: {arg}"


def _act_add_task(arg: str) -> str:
    if not arg.strip():
        return "nada para agendar"
    memory.add_task(arg)
    return f"tarefa criada: {arg}"


def _act_browse(arg: str) -> str:
    url = browse_url(arg)
    # webbrowser abre no navegador padrão da máquina que roda o servidor.
    webbrowser.open(url)
    return f"abrindo {url}"


def _act_unavailable(name: str):
    def handler(arg: str) -> str:
        raise RuntimeError(
            f"{name} ainda não implementado neste servidor (argumento: {arg!r})"
        )

    return handler


registry.register("REMEMBER", _act_remember)
registry.register("ADD_TASK", _act_add_task)
registry.register("BROWSE", _act_browse)
# BUILD e PROMPT_PROJECT dependem de subprocessos do Claude Code; declarados
# para falhar de forma explícita em vez de sumir silenciosamente.
registry.register("BUILD", _act_unavailable("BUILD"))
registry.register("PROMPT_PROJECT", _act_unavailable("PROMPT_PROJECT"))


async def run_action(action: Action, ws: WebSocket) -> None:
    """Executa uma ação e reporta o resultado. Nunca derruba a conversa."""
    if action.name == "RESEARCH":
        await ws.send_json({"type": "action", "name": "RESEARCH", "status": "started"})
        reply = await brain.research(action.argument)
        await ws.send_json(
            {
                "type": "action",
                "name": "RESEARCH",
                "status": "done",
                "result": reply.text,
                "model": reply.model,
            }
        )
        return

    try:
        # Handlers são síncronos e alguns bloqueiam (subprocess, rede);
        # sair da thread do event loop evita travar o WebSocket.
        result = await asyncio.to_thread(registry.dispatch, action)
        status, detail = "done", result
    except Exception as exc:  # noqa: BLE001
        log.warning("ação %s falhou: %s", action.name, exc)
        status, detail = "error", str(exc)

    await ws.send_json(
        {"type": "action", "name": action.name, "status": status, "result": detail}
    )


# ---------------------------------------------------------------- websocket
@app.get("/health")
async def health() -> dict:
    return {
        "ok": True,
        "llm": brain.available,
        "tts": tts.name,
        "macos_integrations": is_macos(),
    }


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    history: list[dict] = []
    await ws.send_json(
        {
            "type": "ready",
            "user_name": cfg.user_name,
            "llm": brain.available,
            "tts": tts.name,
        }
    )

    try:
        while True:
            message = await ws.receive_json()
            if message.get("type") != "transcript":
                continue
            text = (message.get("text") or "").strip()
            if not text:
                continue

            log.info("usuário: %s", text)
            history.append({"role": "user", "content": text})
            del history[:-MAX_TURNS]

            memories = [f.content for f in memory.recall(text, limit=5)]
            await ws.send_json({"type": "thinking"})

            # Acumula a resposta inteira antes de falar: as etiquetas [ACTION:…]
            # vêm no fim, e falar em streaming leria etiquetas em voz alta.
            parts: list[str] = []
            async for chunk in brain.stream_voice_reply(history, memories):
                parts.append(chunk)
                await ws.send_json({"type": "delta", "text": chunk})

            full = "".join(parts)
            spoken, found = parse(full)
            history.append({"role": "assistant", "content": full})

            await ws.send_json({"type": "reply", "text": spoken})

            audio = await tts.synthesize(spoken) if spoken else None
            if audio:
                await ws.send_bytes(audio)
            else:
                # Sem áudio do servidor: o navegador fala com a Web Speech API.
                await ws.send_json({"type": "speak", "text": spoken})

            for action in found:
                await run_action(action, ws)

    except WebSocketDisconnect:
        log.info("cliente desconectou")
    except Exception:  # noqa: BLE001
        log.exception("erro no websocket")
        with contextlib.suppress(Exception):
            await ws.close(code=1011)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=cfg.host, port=cfg.port)
