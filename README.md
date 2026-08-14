# Coach Lily — Aulas particulares de Jiu-Jitsu

Site de página única para as aulas particulares da Lily. HTML/CSS/JS puro, sem build e sem dependências — é só abrir o `index.html`.

Visual construído em cima do **ORYZO AI Style Reference**: canvas quente escuro (`#100904`), tipografia creme (`#ffedd7`), tudo em caixa alta peso 500, com uma única voz em caixa mista peso 400 nos textos de 29px. Divisores tracejados de 1px, sem sombras, cada seção ocupando 100vh.

## Conteúdo do site

| Seção | O que tem |
|---|---|
| Hero | Foto full-bleed, wordmark `COACH LILY`, card de credencial e card de preço |
| Method | Reveal em 3 colunas: título / foto / texto descritivo |
| The work | Índice de 4 focos: fundamentos, guarda e passagem, preparação para competição, defesa pessoal |
| Private | Tabela de valores e o único botão sólido do site (`TEXT 909 721 2361`) |
| Contact | Formulário de solicitação + telefone direto |

**Valor:** $100 por 60 minutos. **Contato:** 909 721 2361.

## Adicionar a foto

O site espera **uma** foto dentro da pasta `assets/`, com o nome:

```
lily-01
```

A extensão pode ser `.jpg`, `.jpeg`, `.png` ou `.webp` — o site tenta todas até achar. O que importa é o nome ser `lily-01`. Enquanto o arquivo não estiver lá, o site mostra um placeholder discreto no lugar (não quebra o layout).

> **Foto de iPhone:** se o arquivo for `.HEIC`, converta para JPG antes — nenhum navegador abre HEIC. No iPhone: Ajustes → Câmera → Formatos → "Mais compatível".

A mesma foto é usada em dois tratamentos diferentes por CSS: colorida e escurecida no hero, e dessaturada em modo *void* na seção Method. Para adicionar mais fotos depois, é só duplicar o bloco `.reveal` e apontar para `assets/lily-02.jpg`, etc.

## Formulário de contato

Não tem back-end. Ao enviar, o formulário monta uma mensagem de SMS já preenchida (nome, telefone, foco e disponibilidade) e abre o app de mensagens do visitante apontando para 909 721 2361. Funciona direto no celular, que é de onde a maioria vai acessar.

## Como rodar

Abra o `index.html` no navegador, ou sirva a pasta:

```bash
python3 -m http.server 8080
```

e acesse `http://localhost:8080`.

## Publicar

Como é só arquivo estático, dá para publicar em GitHub Pages, Netlify ou Vercel sem configuração — é só apontar para a raiz do repositório.

## Tipografia

O design original usa `halyard-display-variable`, que é uma fonte paga. O site carrega **Inter** pelo Google Fonts como substituta estrutural, com fallback para a fonte do sistema caso não haja internet.

---

`jarvis.html` é o assistente de voz que estava neste repositório antes, mantido intacto.
