# J.A.R.V.I.S. Web

Assistente de voz pessoal no navegador, inspirado no J.A.R.V.I.S. Feito em um único
arquivo HTML/CSS/JS, sem dependências de build.

## Como usar

1. Clone o repositório:

   ```bash
   git clone https://github.com/hawazimsantos-beep/Hawann.git
   cd Hawann
   ```

2. **Sirva a pasta por HTTP — não abra o arquivo direto do disco.** Navegadores só
   liberam o microfone em origem segura (`https://` ou `localhost`); em `file://` o
   reconhecimento de voz não funciona. Na pasta do projeto:

   ```bash
   python3 -m http.server 8080
   ```

   e acesse `http://localhost:8080`. Publicar via GitHub Pages também serve, pois é HTTPS.
3. Use um navegador baseado em Chromium (Chrome ou Edge) — são os únicos com suporte
   completo à Web Speech API.
4. Clique no **núcleo central** para inicializar e conceda a permissão de microfone.
5. Diga **"Bom dia, Jarvis"** para acordar o assistente. Ele responde e passa a aceitar
   comandos até você mandar dormir.

Se abrir em `file://`, sem microfone ou em um navegador sem Web Speech API, a página
detecta isso, avisa no topo e entra em **modo texto**: o campo no rodapé do painel
aceita os mesmos comandos digitados.

### Comandos

| Comando | O que faz |
|---|---|
| "bom dia jarvis" (ou "oi jarvis", "fala jarvis") | acorda o assistente |
| "que horas são" | fala a hora atual |
| "que dia é hoje" | fala a data e o dia da semana |
| "abrir youtube" / "abrir google" | abre o site em nova aba |
| "pesquise por [algo]" | abre a busca do Google |
| "conte uma piada" | conta uma piada |
| "como você está" | reporta o status |
| "obrigado" | responde a cortesia |
| "jarvis, pare" | volta ao modo de espera |

Comandos que abrem uma nova aba podem esbarrar no bloqueador de pop-ups quando
disparados por voz, já que não há clique do usuário envolvido. Nesse caso o Jarvis
detecta o bloqueio e oferece um link clicável no registro de interação.

## Tecnologias

- Web Speech API (`SpeechRecognition` para ouvir, `SpeechSynthesis` para falar)
- Web Audio API (`AnalyserNode`) para o visualizador de áudio
- HTML/CSS/JS puro, sem frameworks ou etapa de build

## Limitações conhecidas

- Requer navegador com suporte à Web Speech API (Chrome/Edge). Firefox não tem
  `SpeechRecognition`; no Safari ele existe mas é instável. Ambos caem no modo texto.
- O reconhecimento do Chrome envia o áudio para servidores do Google, então precisa de
  internet ativa mesmo com a página servida localmente.
- A qualidade da voz depende das vozes instaladas no sistema operacional.
