# J.A.R.V.I.S.

Assistente de voz pessoal, inspirado no J.A.R.V.I.S. O repositório traz duas
versões, com propósitos diferentes:

| Versão | Onde | O que é |
|---|---|---|
| **Autônoma** | `index.html` | Um arquivo só. Abre no navegador e funciona, sem servidor, sem chave de API. Respostas por regras fixas. |
| **Full-stack** | `server.py` + `frontend/` | Backend FastAPI conversando com o Claude, memória persistente, sistema de ações e orbe 3D. Exige chave da API. |

Comece pela autônoma para ver a coisa funcionando; use a full-stack quando
quiser inteligência de verdade por trás.

---

## Versão autônoma

1. Clone o repositório:

   ```bash
   git clone https://github.com/hawazimsantos-beep/Hawann.git
   cd Hawann
   ```

2. **Sirva a pasta por HTTP — não abra o arquivo direto do disco.** Navegadores
   só liberam o microfone em origem segura (`https://` ou `localhost`); em
   `file://` o reconhecimento de voz não funciona.

   ```bash
   python3 -m http.server 8080
   ```

   e acesse `http://localhost:8080`.
3. Use Chrome ou Edge — são os únicos com suporte completo à Web Speech API.
4. Clique no **núcleo central** e conceda o microfone.
5. Diga **"Bom dia, Jarvis"** para acordar o assistente.

Sem microfone ou sem Web Speech API, a página detecta, avisa e entra em **modo
texto**: o campo no rodapé aceita os mesmos comandos digitados.

### Comandos

| Comando | O que faz |
|---|---|
| "bom dia jarvis" (ou "oi jarvis", "fala jarvis") | acorda o assistente |
| "que horas são" / "que dia é hoje" | fala a hora ou a data |
| "abrir youtube" / "abrir google" | abre o site em nova aba |
| "pesquise por [algo]" | abre a busca do Google |
| "conte uma piada" | conta uma piada |
| "como você está" / "obrigado" | conversa |
| "jarvis, pare" | volta ao modo de espera |

Comandos que abrem uma aba podem esbarrar no bloqueador de pop-ups quando
disparados por voz, já que não há clique envolvido. Nesse caso o Jarvis detecta
o bloqueio e oferece um link clicável no registro.

---

## Versão full-stack

### Instalação

```bash
# 1. Ambiente
cp .env.example .env          # e preencha ANTHROPIC_API_KEY

# 2. Backend
pip install -r requirements.txt

# 3. Frontend
cd frontend && npm install && cd ..

# 4. Backend (terminal 1)
python3 -m uvicorn server:app --port 8000

# 5. Frontend (terminal 2)
cd frontend && npm run dev
```

Abra `http://localhost:5173` no Chrome, clique em **OUVIR** e fale — ou digite,
que funciona igual.

### Arquitetura

```
Microfone -> Web Speech API -> WebSocket -> FastAPI -> Claude Haiku -> TTS -> Alto-falante
                                              |
                                              +-> memória (SQLite FTS5)
                                              +-> ações [ACTION:...]
                                                    +-> RESEARCH -> Claude Opus
```

| Camada | Tecnologia |
|---|---|
| Backend | FastAPI + Python |
| Frontend | Vite + TypeScript + Three.js |
| Comunicação | WebSocket (JSON + áudio binário) |
| IA rápida | Claude Haiku 4.5 — resposta falada, baixa latência |
| IA profunda | Claude Opus 5 — pesquisa, com thinking adaptativo |
| Voz | Navegador (padrão) ou Fish Audio |
| Memória | SQLite com FTS5 |

O modelo rápido roda sem thinking e com teto curto de tokens: a resposta vai ser
falada, então latência importa mais que profundidade. O profundo faz o oposto.

### Arquivos

| Arquivo | Função |
|---|---|
| `server.py` | WebSocket, orquestração do turno, despacho de ações |
| `brain.py` | Chamadas ao Claude (rápido e profundo), tratamento de erro |
| `memory.py` | Memória em SQLite com busca full-text |
| `actions.py` | Parsing das etiquetas `[ACTION:…]` e execução |
| `config.py` | Configuração via `.env` |
| `tts.py` | Síntese de voz plugável |
| `frontend/src/orb.ts` | Orbe de partículas em Three.js |
| `frontend/src/voice.ts` | Web Speech API + reprodução de áudio |
| `frontend/src/main.ts` | Máquina de estados do frontend |

### Sistema de ações

O modelo emite etiquetas que o servidor executa. Elas são removidas antes do
TTS — o usuário nunca ouve a etiqueta.

| Etiqueta | Estado |
|---|---|
| `[ACTION:REMEMBER]` | implementado — grava na memória |
| `[ACTION:ADD_TASK]` | implementado — cria tarefa |
| `[ACTION:BROWSE]` | implementado — abre URL ou busca |
| `[ACTION:RESEARCH]` | implementado — pesquisa com Opus 5 |
| `[ACTION:BUILD]` | **não implementado** — falha com erro explícito |
| `[ACTION:PROMPT_PROJECT]` | **não implementado** — falha com erro explícito |

### Testes

```bash
python3 tests/test_memory.py    # memória e FTS5
python3 tests/test_actions.py   # parsing de etiquetas e URLs
python3 tests/test_server.py    # turno completo pelo WebSocket, com LLM dublado
cd frontend && npm run build    # type-check + build
```

Os testes do servidor substituem o Claude por um dublê, então rodam sem chave
de API.

### O que ainda não existe

Honestidade sobre o estado atual:

- **Integrações macOS** (Calendar, Mail, Notes) — o utilitário de AppleScript
  está em `actions.py`, mas os módulos que o usam não foram escritos. Só
  funcionariam em macOS.
- **Fish Audio** — o cliente existe em `tts.py`, escrito a partir do contrato
  público da API, mas **nunca foi executado contra o serviço**. Sem
  `FISH_API_KEY`, o padrão é a voz do navegador, que funciona.
- **`[ACTION:BUILD]` e `[ACTION:PROMPT_PROJECT]`** — dependeriam de subprocessos
  do Claude Code. Registrados para falhar de forma visível, não silenciosa.
- **Automação de navegador** via Playwright.

### Degradação

O servidor sobe e é útil mesmo incompleto: sem `ANTHROPIC_API_KEY` ele responde
dizendo que falta a chave em vez de quebrar; sem `FISH_API_KEY` a voz vem do
navegador; sem microfone ou fora de origem segura, o frontend desabilita o botão
e segue no modo texto. `GET /health` reporta o que está ativo.

---

## Limitações conhecidas

- Requer navegador com Web Speech API (Chrome/Edge). Firefox não tem
  `SpeechRecognition`; no Safari existe mas é instável. Ambos caem no modo texto.
- O reconhecimento do Chrome envia o áudio para servidores do Google, então
  precisa de internet ativa mesmo com a página servida localmente.
- A qualidade da voz do navegador depende das vozes instaladas no sistema.

## Aviso

Projeto independente de fã, sem qualquer vínculo com a Marvel Entertainment ou
a The Walt Disney Company. O nome e o personagem J.A.R.V.I.S. são propriedade da
Marvel Entertainment.
