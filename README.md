# J.A.R.V.I.S. Web

Assistente de voz pessoal no navegador, inspirado no J.A.R.V.I.S. Feito em um único arquivo HTML/CSS/JS, sem dependências externas de build — basta abrir no navegador.

## Como usar

1. Abra `index.html` em um navegador baseado em Chromium (Chrome ou Edge) — são os únicos com suporte completo à Web Speech API.
2. Se abrir o arquivo direto do disco (`file://`), o reconhecimento de voz pode não funcionar em alguns navegadores. Se isso acontecer, sirva a pasta localmente:
   ```bash
   python3 -m http.server 8080
   ```
   e acesse `http://localhost:8080`.
3. Clique em **ATIVAR** e conceda permissão de microfone quando solicitado.
4. Fale "Jarvis" seguido de um comando, por exemplo:
   - "Jarvis, que horas são"
   - "Jarvis, que dia é hoje"
   - "Jarvis, abrir YouTube"
   - "Jarvis, pesquisar receita de bolo"
   - "Jarvis, conte uma piada"
   - "Jarvis, qual seu nome"
   - "Jarvis, ajuda"
   - "Jarvis, desligar"

O botão **TESTAR VOZ** faz o Jarvis falar uma frase de teste (usa a síntese de voz do navegador) e **LIMPAR** reinicia o histórico da conversa.

### Modo texto

Se preferir não usar o microfone (ou estiver em um navegador sem suporte a reconhecimento de voz), digite o comando no campo de texto abaixo dos botões e clique em **ENVIAR** — funciona com os mesmos comandos da voz, sem precisar dizer "Jarvis" antes.

## Tecnologias

- Web Speech API (`SpeechRecognition` para ouvir, `SpeechSynthesis` para falar)
- HTML/CSS/JS puro, sem frameworks ou etapa de build

## Limitações conhecidas

- Requer um navegador com suporte à Web Speech API (Chrome/Edge); Firefox e Safari têm suporte parcial ou nenhum.
- A qualidade da voz sintetizada depende das vozes instaladas no sistema operacional/navegador do usuário.
- O reconhecimento de voz precisa de permissão de microfone e, em geral, de um contexto seguro (`https://` ou `localhost`).
