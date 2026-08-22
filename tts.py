"""Síntese de voz, plugável.

Dois backends:
  browser — o servidor manda só o texto e o navegador fala com a Web Speech API.
            Zero configuração, funciona offline. É o padrão.
  fish    — Fish Audio, para a voz do JARVIS de verdade. Exige FISH_API_KEY.

AVISO: o backend 'fish' NÃO foi testado — foi escrito a partir do contrato
público da API, sem chave para exercitá-lo. Trate-o como ponto de partida e
confira o formato de resposta contra a documentação antes de confiar nele.
"""
from __future__ import annotations

import logging
from typing import Protocol

log = logging.getLogger("jarvis.tts")

FISH_ENDPOINT = "https://api.fish.audio/v1/tts"


class TTS(Protocol):
    name: str

    async def synthesize(self, text: str) -> bytes | None:
        """Devolve áudio, ou None quando quem fala é o navegador."""


class BrowserTTS:
    """Não sintetiza nada: delega ao navegador. Sempre disponível."""

    name = "browser"

    async def synthesize(self, text: str) -> bytes | None:
        return None


class FishAudioTTS:
    """Fish Audio. NÃO VERIFICADO — veja o aviso no topo do módulo."""

    name = "fish"

    def __init__(self, api_key: str, voice_id: str | None = None) -> None:
        self.api_key = api_key
        self.voice_id = voice_id

    async def synthesize(self, text: str) -> bytes | None:
        try:
            import httpx
        except ImportError:
            log.error("httpx não instalado; caindo para a voz do navegador")
            return None

        payload: dict[str, object] = {"text": text, "format": "mp3"}
        if self.voice_id:
            payload["reference_id"] = self.voice_id

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    FISH_ENDPOINT,
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json=payload,
                )
                resp.raise_for_status()
                return resp.content
        except Exception:  # noqa: BLE001
            # Falha de TTS nunca deve derrubar a conversa: o navegador assume.
            log.exception("Fish Audio falhou; caindo para a voz do navegador")
            return None


def build(fish_api_key: str | None, voice_id: str | None = None) -> TTS:
    if fish_api_key:
        log.info("TTS: Fish Audio (não verificado)")
        return FishAudioTTS(fish_api_key, voice_id)
    log.info("TTS: voz do navegador")
    return BrowserTTS()
