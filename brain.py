"""Camada de LLM do JARVIS.

Dois caminhos, como manda a arquitetura:
  - rápido  (Haiku 4.5): responde a voz. Latência importa mais que profundidade,
    então sem thinking e com teto de tokens curto.
  - profundo (Opus 5):   pesquisa e tarefas complexas, com thinking adaptativo.
"""
from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass

from config import DEEP_MODEL, FAST_MODEL, Config

log = logging.getLogger("jarvis.brain")

try:  # o servidor deve subir mesmo sem a SDK instalada, em modo degradado
    import anthropic
except ImportError:  # pragma: no cover
    anthropic = None  # type: ignore[assignment]

VOICE_SYSTEM = """Você é o JARVIS, assistente pessoal de {user_name}.

Sua resposta será falada em voz alta, não lida. Portanto:
- Seja breve. Uma a três frases, salvo quando pedirem detalhe.
- Nada de markdown, listas com marcador, emoji ou blocos de código — nada disso
  se pronuncia bem.
- Escreva números e datas por extenso quando ajudar a leitura em voz alta.
- Trate o usuário por "{user_name}". Tom: competente, seco, levemente formal.

Quando o pedido exigir uma ação de sistema, emita a etiqueta correspondente numa
linha própria, sempre no fim da resposta, e nunca a mencione em voz:
[ACTION:BUILD] <descrição do que construir>
[ACTION:BROWSE] <url ou termo de busca>
[ACTION:RESEARCH] <tópico a pesquisar a fundo>
[ACTION:ADD_TASK] <tarefa>
[ACTION:REMEMBER] <fato a memorizar>

Emita uma etiqueta apenas quando o usuário claramente pedir a ação. Conversa
comum não leva etiqueta."""

RESEARCH_SYSTEM = """Você é o módulo de pesquisa do JARVIS. Produza uma análise
completa e bem estruturada do tópico pedido, em português. Use markdown — este
texto será lido na tela, não falado."""


@dataclass
class Reply:
    text: str
    model: str


class Brain:
    """Fachada sobre a API do Claude, com degradação graciosa."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self.client = None
        if cfg.has_llm and anthropic is not None:
            self.client = anthropic.AsyncAnthropic(api_key=cfg.anthropic_api_key)
        elif not cfg.has_llm:
            log.warning("ANTHROPIC_API_KEY ausente — respostas do LLM desativadas.")
        else:
            log.warning("pacote 'anthropic' não instalado — respostas do LLM desativadas.")

    @property
    def available(self) -> bool:
        return self.client is not None

    def _voice_system(self, memories: list[str]) -> str:
        system = VOICE_SYSTEM.format(user_name=self.cfg.user_name)
        if memories:
            recalled = "\n".join(f"- {m}" for m in memories)
            system += f"\n\nFatos que você já sabe sobre o usuário:\n{recalled}"
        return system

    async def stream_voice_reply(
        self, history: list[dict], memories: list[str] | None = None
    ) -> AsyncIterator[str]:
        """Gera a resposta falada em pedaços, para o TTS começar antes do fim."""
        if self.client is None:
            yield (
                "Não tenho acesso ao modelo de linguagem no momento, "
                f"{self.cfg.user_name}. Verifique a chave da API."
            )
            return

        try:
            async with self.client.messages.stream(
                model=FAST_MODEL,
                max_tokens=1024,  # resposta falada é curta por design
                system=self._voice_system(memories or []),
                messages=history,
            ) as stream:
                async for chunk in stream.text_stream:
                    yield chunk
        except Exception as exc:  # noqa: BLE001 - convertido em fala logo abaixo
            yield _humanize_error(exc, self.cfg.user_name)

    async def research(self, topic: str) -> Reply:
        """Pesquisa profunda com Opus 5. Retorna markdown, não fala."""
        if self.client is None:
            return Reply("Modelo indisponível: falta a chave da API.", DEEP_MODEL)

        try:
            # Streaming porque max_tokens alto estoura o timeout HTTP.
            # fallbacks="default" faz o servidor rotear por categoria caso o
            # pedido seja recusado, em vez de devolver uma resposta vazia.
            async with self.client.beta.messages.stream(
                model=DEEP_MODEL,
                max_tokens=32000,
                system=RESEARCH_SYSTEM,
                thinking={"type": "adaptive"},
                output_config={"effort": "high"},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                messages=[{"role": "user", "content": topic}],
            ) as stream:
                message = await stream.get_final_message()
        except Exception as exc:  # noqa: BLE001
            return Reply(_humanize_error(exc, self.cfg.user_name), DEEP_MODEL)

        # stop_reason precisa ser checado antes de ler o conteúdo: numa recusa
        # o content pode vir vazio e indexá-lo lançaria IndexError.
        if getattr(message, "stop_reason", None) == "refusal":
            return Reply(
                "O modelo recusou esse pedido de pesquisa.", getattr(message, "model", DEEP_MODEL)
            )

        text = "\n".join(b.text for b in message.content if b.type == "text")
        return Reply(text or "(sem conteúdo)", getattr(message, "model", DEEP_MODEL))


def _humanize_error(exc: Exception, user_name: str) -> str:
    """Traduz falhas da API em algo que faça sentido dito em voz alta."""
    if anthropic is None:
        return f"Erro inesperado, {user_name}: {exc}"
    # Do mais específico para o mais genérico: 404 e 400 não adianta repetir,
    # 429 e 5xx sim.
    if isinstance(exc, anthropic.NotFoundError):
        return f"O modelo pedido não existe, {user_name}."
    if isinstance(exc, anthropic.RateLimitError):
        return f"Atingi o limite de requisições, {user_name}. Tente daqui a pouco."
    if isinstance(exc, anthropic.AuthenticationError):
        return f"A chave da API foi recusada, {user_name}."
    if isinstance(exc, anthropic.APIStatusError):
        return f"A API respondeu com erro {exc.status_code}, {user_name}."
    if isinstance(exc, anthropic.APIConnectionError):
        return f"Não consegui alcançar a API, {user_name}. Verifique a conexão."
    log.exception("erro inesperado no brain")
    return f"Encontrei um erro inesperado, {user_name}."
