/**
 * Máquina de estados do frontend: conecta ao servidor, encaminha o que o
 * usuário fala ou digita, e devolve a resposta em voz.
 */
import { Orb } from "./orb";
import { Listener, Speaker, recognitionSupported, secureOrigin } from "./voice";

type ServerMessage =
  | { type: "ready"; user_name: string; llm: boolean; tts: string }
  | { type: "thinking" }
  | { type: "delta"; text: string }
  | { type: "reply"; text: string }
  | { type: "speak"; text: string }
  | { type: "action"; name: string; status: string; result?: string; model?: string };

const COLOR_IDLE = 0x4fd6ff;
const COLOR_SPEAKING = 0xffb84f;
const COLOR_ERROR = 0xff5b6e;

const $ = <T extends HTMLElement>(id: string): T => {
  const el = document.getElementById(id);
  if (!el) throw new Error(`elemento #${id} não encontrado`);
  return el as T;
};

const statusEl = $<HTMLDivElement>("status");
const logEl = $<HTMLDivElement>("log");
const inputEl = $<HTMLInputElement>("input");
const micBtn = $<HTMLButtonElement>("mic");
const sendBtn = $<HTMLButtonElement>("send");

const orb = new Orb($<HTMLCanvasElement>("orb"));
const speaker = new Speaker((level) => orb.setLevel(level));

function setStatus(text: string, isError = false): void {
  statusEl.textContent = text;
  statusEl.classList.toggle("error", isError);
}

function log(kind: "you" | "jarvis" | "sys", text: string): void {
  const div = document.createElement("div");
  div.className = `line ${kind}`;
  const label = kind === "you" ? "VOCÊ" : kind === "jarvis" ? "JARVIS" : "";
  // textContent, não innerHTML: o transcrito vem da fala do usuário e do
  // modelo — nada disso deve ser interpretado como marcação.
  div.textContent = label ? `${label}  ${text}` : text;
  logEl.appendChild(div);
  logEl.scrollTop = logEl.scrollHeight;
}

// ------------------------------------------------------------- websocket
const wsUrl = (): string => {
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  const host = import.meta.env.DEV ? "localhost:8000" : location.host;
  return `${proto}//${host}/ws`;
};

let socket: WebSocket | null = null;
let retry = 0;

function connect(): void {
  const ws = new WebSocket(wsUrl());
  ws.binaryType = "arraybuffer";
  socket = ws;

  ws.onopen = () => {
    retry = 0;
    setStatus("SISTEMA ONLINE");
  };

  ws.onmessage = async (event: MessageEvent) => {
    if (event.data instanceof ArrayBuffer) {
      orb.setColor(COLOR_SPEAKING);
      await speaker.playAudio(event.data);
      orb.setColor(COLOR_IDLE);
      return;
    }
    handle(JSON.parse(event.data) as ServerMessage);
  };

  ws.onerror = () => setStatus("ERRO DE CONEXÃO", true);

  ws.onclose = () => {
    socket = null;
    orb.setColor(COLOR_ERROR);
    // Backoff exponencial com teto: reconectar em rajada não ajuda ninguém.
    const delay = Math.min(30000, 1000 * 2 ** retry++);
    setStatus(`DESCONECTADO — RECONECTANDO EM ${Math.round(delay / 1000)}s`, true);
    setTimeout(connect, delay);
  };
}

async function handle(msg: ServerMessage): Promise<void> {
  switch (msg.type) {
    case "ready":
      setStatus(msg.llm ? "SISTEMA ONLINE" : "ONLINE — SEM MODELO (verifique a chave)", !msg.llm);
      log("sys", `Conectado. Voz: ${msg.tts}.`);
      break;
    case "thinking":
      setStatus("PROCESSANDO...");
      break;
    case "delta":
      break; // o texto parcial já chega inteiro no 'reply'
    case "reply":
      if (msg.text) log("jarvis", msg.text);
      break;
    case "speak":
      orb.setColor(COLOR_SPEAKING);
      setStatus("FALANDO...");
      await speaker.speak(msg.text);
      orb.setColor(COLOR_IDLE);
      setStatus("SISTEMA ONLINE");
      break;
    case "action":
      log("sys", `[${msg.name}] ${msg.status}${msg.result ? `: ${msg.result}` : ""}`);
      break;
  }
}

// ------------------------------------------------------------- entrada
function send(text: string): void {
  const clean = text.trim();
  if (!clean) return;
  if (socket?.readyState !== WebSocket.OPEN) {
    log("sys", "Sem conexão com o servidor.");
    return;
  }
  log("you", clean);
  socket.send(JSON.stringify({ type: "transcript", text: clean }));
}

const listener = new Listener(
  (text) => send(text),
  (listening, error) => {
    micBtn.textContent = listening ? "OUVINDO" : "OUVIR";
    if (error) {
      setStatus(`MICROFONE: ${error}`, true);
      log("sys", `Reconhecimento de voz falhou: ${error}`);
    }
  },
);

micBtn.addEventListener("click", () => {
  speaker.unlock(); // dentro do gesto do usuário, senão o áudio fica bloqueado
  if (listener.active) {
    listener.stop();
  } else {
    listener.start();
  }
});

sendBtn.addEventListener("click", () => {
  speaker.unlock();
  send(inputEl.value);
  inputEl.value = "";
});

inputEl.addEventListener("keydown", (event) => {
  if (event.key !== "Enter") return;
  speaker.unlock();
  send(inputEl.value);
  inputEl.value = "";
});

// ------------------------------------------------------------- arranque
if (!secureOrigin()) {
  micBtn.disabled = true;
  log("sys", "Origem insegura (file://). O microfone só funciona em https ou localhost — use o modo texto.");
} else if (!recognitionSupported()) {
  micBtn.disabled = true;
  log("sys", "Este navegador não tem reconhecimento de voz. Use Chrome ou Edge, ou o modo texto.");
}

connect();
