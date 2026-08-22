/**
 * Entrada e saída de voz no navegador.
 *
 * Entrada: Web Speech API (SpeechRecognition) — só existe em Chromium.
 * Saída:   áudio vindo do servidor (Fish Audio) ou, na falta dele, a
 *          SpeechSynthesis do próprio navegador.
 *
 * Ambos os caminhos expõem o nível de áudio para o orbe reagir.
 */

// A lib DOM do TypeScript ainda não declara a Web Speech API (ela é um rascunho
// implementado só em Chromium), então o mínimo necessário vai declarado aqui.
interface SpeechRecognitionAlternative { readonly transcript: string }
interface SpeechRecognitionResult {
  readonly isFinal: boolean;
  readonly length: number;
  [index: number]: SpeechRecognitionAlternative;
}
interface SpeechRecognitionResultList {
  readonly length: number;
  [index: number]: SpeechRecognitionResult;
}
interface SpeechRecognitionEvent extends Event {
  readonly results: SpeechRecognitionResultList;
}
interface SpeechRecognitionErrorEvent extends Event { readonly error: string }
interface SpeechRecognition extends EventTarget {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  maxAlternatives: number;
  onstart: (() => void) | null;
  onend: (() => void) | null;
  onresult: ((event: SpeechRecognitionEvent) => void) | null;
  onerror: ((event: SpeechRecognitionErrorEvent) => void) | null;
  start(): void;
  stop(): void;
}

type Ctor = new () => SpeechRecognition;

declare global {
  interface Window {
    SpeechRecognition?: Ctor;
    webkitSpeechRecognition?: Ctor;
    webkitAudioContext?: typeof AudioContext;
  }
}

export const recognitionSupported = (): boolean =>
  Boolean(window.SpeechRecognition ?? window.webkitSpeechRecognition);

/** Origem segura: sem isso o navegador nunca concede o microfone. */
export const secureOrigin = (): boolean =>
  window.isSecureContext && Boolean(navigator.mediaDevices?.getUserMedia);

export class Listener {
  private recognition: SpeechRecognition | null = null;
  private wantListening = false;

  constructor(
    private readonly onFinal: (text: string) => void,
    private readonly onState: (listening: boolean, error?: string) => void,
  ) {
    const Impl = window.SpeechRecognition ?? window.webkitSpeechRecognition;
    if (!Impl) return;

    const rec = new Impl();
    rec.lang = "pt-BR";
    rec.continuous = true;
    rec.interimResults = false;
    rec.maxAlternatives = 1;

    rec.onstart = () => this.onState(true);
    rec.onresult = (event: SpeechRecognitionEvent) => {
      const result = event.results[event.results.length - 1];
      if (result.isFinal) this.onFinal(result[0].transcript.trim());
    };
    rec.onerror = (event: SpeechRecognitionErrorEvent) => {
      // Silêncio prolongado é normal: o onend reinicia sozinho.
      if (event.error === "no-speech" || event.error === "aborted") return;
      this.wantListening = false;
      this.onState(false, event.error);
    };
    rec.onend = () => {
      this.onState(false);
      // O Chrome encerra sozinho depois de um tempo; reabre enquanto quisermos.
      if (this.wantListening) setTimeout(() => this.start(), 300);
    };

    this.recognition = rec;
  }

  start(): void {
    if (!this.recognition) return;
    this.wantListening = true;
    try {
      this.recognition.start();
    } catch {
      /* já iniciado */
    }
  }

  stop(): void {
    this.wantListening = false;
    try {
      this.recognition?.stop();
    } catch {
      /* já parado */
    }
  }

  get active(): boolean {
    return this.wantListening;
  }
}

export class Speaker {
  private ctx: AudioContext | null = null;
  private analyser: AnalyserNode | null = null;
  private data = new Uint8Array(new ArrayBuffer(0));

  constructor(private readonly onLevel: (level: number) => void) {}

  /** Precisa ser chamado dentro de um gesto do usuário: o autoplay exige. */
  unlock(): void {
    if (this.ctx) return;
    const Impl = window.AudioContext ?? window.webkitAudioContext;
    if (!Impl) return;
    this.ctx = new Impl();
    this.analyser = this.ctx.createAnalyser();
    this.analyser.fftSize = 256;
    this.analyser.connect(this.ctx.destination);
    this.data = new Uint8Array(new ArrayBuffer(this.analyser.frequencyBinCount));
  }

  /** Toca áudio vindo do servidor e alimenta o orbe com o nível real. */
  async playAudio(bytes: ArrayBuffer): Promise<void> {
    this.unlock();
    if (!this.ctx || !this.analyser) return;
    if (this.ctx.state === "suspended") await this.ctx.resume();

    const buffer = await this.ctx.decodeAudioData(bytes.slice(0));
    const source = this.ctx.createBufferSource();
    source.buffer = buffer;
    source.connect(this.analyser);

    let running = true;
    const pump = () => {
      if (!running || !this.analyser) return;
      this.analyser.getByteFrequencyData(this.data);
      let sum = 0;
      for (const v of this.data) sum += v;
      this.onLevel(sum / this.data.length / 255);
      requestAnimationFrame(pump);
    };

    return new Promise((resolve) => {
      source.onended = () => {
        running = false;
        this.onLevel(0);
        resolve();
      };
      source.start();
      pump();
    });
  }

  /**
   * Fala com a voz do navegador. A SpeechSynthesis não expõe o sinal de áudio,
   * então o nível é simulado — o orbe pulsa em vez de ficar parado.
   */
  speak(text: string): Promise<void> {
    if (!text || !("speechSynthesis" in window)) return Promise.resolve();

    speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = "pt-BR";
    utter.rate = 1.02;
    utter.pitch = 0.85;

    const voice = speechSynthesis
      .getVoices()
      .find((v) => /pt[-_]BR/i.test(v.lang));
    if (voice) utter.voice = voice;

    return new Promise((resolve) => {
      let settled = false;
      let phase = 0;
      const tick = setInterval(() => {
        phase += 0.35;
        this.onLevel(0.35 + Math.sin(phase) * 0.25);
      }, 60);

      const finish = () => {
        if (settled) return;
        settled = true;
        clearInterval(tick);
        clearTimeout(watchdog);
        this.onLevel(0);
        resolve();
      };
      // O Chrome às vezes engole onend em falas longas; sem isto o orbe
      // ficaria pulsando para sempre e o turno nunca terminaria.
      const watchdog = setTimeout(finish, Math.max(5000, text.length * 130));

      utter.onend = finish;
      utter.onerror = finish;
      speechSynthesis.speak(utter);
    });
  }
}
