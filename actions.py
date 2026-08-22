"""Sistema de ações: extrai etiquetas [ACTION:X] da resposta e as executa.

O texto que sobra depois de remover as etiquetas é o que vai para o TTS — o
usuário nunca ouve "colchete ACTION dois pontos BUILD".
"""
from __future__ import annotations

import logging
import platform
import re
import shutil
import subprocess
import urllib.parse
from dataclasses import dataclass
from typing import Callable

log = logging.getLogger("jarvis.actions")

# Etiqueta numa linha própria: [ACTION:NOME] argumento livre até o fim da linha.
ACTION_RE = re.compile(r"^[ \t]*\[ACTION:([A-Z_]+)\][ \t]*(.*)$", re.MULTILINE)

KNOWN = {"BUILD", "BROWSE", "RESEARCH", "ADD_TASK", "REMEMBER", "PROMPT_PROJECT"}


@dataclass(frozen=True)
class Action:
    name: str
    argument: str


def parse(text: str) -> tuple[str, list[Action]]:
    """Separa a fala das ações.

    Devolve (texto_falado, ações). Etiquetas desconhecidas são descartadas do
    texto falado e registradas — melhor engolir do que ler em voz alta.
    """
    actions: list[Action] = []

    def collect(match: re.Match[str]) -> str:
        name, arg = match.group(1), match.group(2).strip()
        if name in KNOWN:
            actions.append(Action(name, arg))
        else:
            log.warning("etiqueta de ação desconhecida ignorada: %s", name)
        return ""

    spoken = ACTION_RE.sub(collect, text)
    # Colapsa as linhas em branco deixadas pelas etiquetas removidas.
    spoken = re.sub(r"\n{3,}", "\n\n", spoken).strip()
    return spoken, actions


def is_macos() -> bool:
    return platform.system() == "Darwin"


def _run_applescript(script: str, timeout: float = 15.0) -> str:
    """Executa AppleScript. Só funciona em macOS."""
    if not is_macos():
        raise RuntimeError("integração disponível apenas em macOS")
    if shutil.which("osascript") is None:
        raise RuntimeError("osascript não encontrado")
    proc = subprocess.run(
        ["osascript", "-e", script], capture_output=True, text=True, timeout=timeout
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "AppleScript falhou")
    return proc.stdout.strip()


def browse_url(target: str) -> str:
    """Transforma o argumento em URL. Termo solto vira busca no Google."""
    target = target.strip()
    if not target:
        raise ValueError("nada para abrir")
    parsed = urllib.parse.urlparse(target)
    if parsed.scheme in ("http", "https"):
        return target
    # "example.com/x" tem ponto e nenhum espaço: trata como domínio.
    if "." in target and " " not in target:
        return f"https://{target}"
    return "https://www.google.com/search?q=" + urllib.parse.quote_plus(target)


class Registry:
    """Despacha ações para handlers. Handlers ausentes viram erro explícito."""

    def __init__(self) -> None:
        self._handlers: dict[str, Callable[[str], str]] = {}

    def register(self, name: str, handler: Callable[[str], str]) -> None:
        self._handlers[name] = handler

    def dispatch(self, action: Action) -> str:
        handler = self._handlers.get(action.name)
        if handler is None:
            raise KeyError(f"sem handler para {action.name}")
        return handler(action.argument)
