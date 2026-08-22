"""Configuração carregada do ambiente (.env)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

# Modelos: o rápido responde a voz (latência importa mais que profundidade),
# o profundo faz pesquisa e tarefas complexas.
FAST_MODEL = "claude-haiku-4-5"
DEEP_MODEL = "claude-opus-5"


def _load_dotenv(path: Path) -> None:
    """Carrega .env sem depender de python-dotenv. Ignora o que já está no ambiente."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip("'\"")
        os.environ.setdefault(key, value)


@dataclass(frozen=True)
class Config:
    anthropic_api_key: str | None = None
    fish_api_key: str | None = None
    user_name: str = "senhor"
    calendar_accounts: tuple[str, ...] = ()
    db_path: Path = Path("jarvis.db")
    host: str = "127.0.0.1"
    port: int = 8000
    # Origens permitidas no WebSocket. O front do Vite roda em 5173.
    allowed_origins: tuple[str, ...] = field(
        default=("http://localhost:5173", "http://127.0.0.1:5173")
    )

    @property
    def has_llm(self) -> bool:
        return bool(self.anthropic_api_key)

    @property
    def has_fish_tts(self) -> bool:
        return bool(self.fish_api_key)


def load(env_file: str | Path = ".env") -> Config:
    _load_dotenv(Path(env_file))
    accounts = os.environ.get("CALENDAR_ACCOUNTS", "")
    return Config(
        anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY") or None,
        fish_api_key=os.environ.get("FISH_API_KEY") or None,
        user_name=os.environ.get("USER_NAME") or "senhor",
        calendar_accounts=tuple(a.strip() for a in accounts.split(",") if a.strip()),
        db_path=Path(os.environ.get("JARVIS_DB", "jarvis.db")),
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
    )
