<p align="center"><img src="docs/banner.png" alt="ABNT Ref Bot — ficha de referência" width="860"></p>

Você cola um link ou um DOI no Discord e recebe a referência no padrão
**ABNT NBR 6023:2018**, com o negrito no lugar certo, pronta para a lista de
referências do TCC, artigo ou dissertação.

```
/referencia link: 10.1590/0102-311x00012345
```

```
SOUZA, Maria de; LIMA, João Pedro. Indicador composto de risco para arboviroses.
Cadernos de Saúde Pública, v. 40, n. 2, p. e00012345, fev. 2024.
DOI: https://doi.org/10.1590/0102-311x00012345. Disponível em: https://doi.org/10.1590/0102-311x00012345.
Acesso em: 14 dez. 2026.
```

---

## O que ele resolve

**Cada tipo no seu formato.** Página da web, artigo de periódico, livro e
capítulo de livro saem diferentes, como a norma pede. O negrito vai no título do
site ou do livro, mas no artigo vai no **nome da revista**, e no capítulo vai no
**título do livro**. Errar isso é o erro mais comum de quem faz referência na mão.

**Os casos chatos da norma:**
- Sem autor pessoal, entra a instituição em caixa alta (MINISTÉRIO DA SAÚDE).
- Sem autor nenhum, a entrada é pelo título, com a primeira palavra em caixa
  alta e sem negrito (CALENDÁRIO nacional de vacinação).
- Partículas ficam com o prenome (COSTA, Lúcia da), e agnomes ficam com o
  sobrenome (ALCÂNTARA NETO, Pedro de).
- Mais de três autores viram *et al.*.
- Meses saem abreviados como a ABNT quer (maio não abrevia).
- Livro sem local ou editora recebe [S. l.] e [s. n.].

**Dados confiáveis primeiro.** Com DOI (no link, digitado ou declarado pela
própria página), os dados vêm do **Crossref**, já separados em sobrenome,
periódico, volume, número e páginas. Sem DOI, o bot lê o que o site publica
sobre si mesmo: as tags `citation_*` das revistas e repositórios, o JSON-LD, o
Open Graph e, por último, o título da aba. Ele também tira o "| Nome do site"
que vem grudado no fim dos títulos.

**O negrito chega ao Word.** O botão **Baixar .rtf** gera um arquivo que abre no
Word, LibreOffice ou Google Docs com o negrito e os acentos no lugar, em Times
12. É só copiar e colar.

<p align="center"><img src="docs/rtf-no-editor.png" alt="Arquivo .rtf aberto no editor" width="720"></p>
<sub align="center">O .rtf gerado pelo bot, aberto no LibreOffice.</sub>

**Ele diz o que não encontrou.** Se faltar autor, data, local ou editora, a ficha
avisa. O botão **Corrigir** abre um formulário para completar à mão, e a
referência é refeita na hora. Só quem pediu a referência pode corrigir a ficha.

**Erros em português, não em código.** "O site bloqueou a leitura automática
(acesso negado). Se for artigo, tente pelo DOI." em vez de `HTTPError 403`.

## A ficha no Discord

Cada resposta é uma ficha com:

- a referência pronta, com o negrito aplicado;
- o **tipo** reconhecido (página, artigo, livro, capítulo), **de onde vieram os
  dados** (Crossref ou a página) e a **data de acesso**;
- um aviso **Revisar antes de usar** quando falta algum dado;
- três botões: **Texto puro** (bloco fácil de copiar), **Baixar .rtf** e
  **Corrigir**.

## Instalar

Precisa do **Python 3.10 ou mais novo**. No Windows, marque *Add Python to PATH*
na instalação.

**1. Criar o bot.** No [Discord Developer Portal](https://discord.com/developers/applications):
*New Application* → *Bot* → *Reset Token* → copie o token (é uma senha, não
publique). Em *OAuth2 → URL Generator*, marque `bot` e `applications.commands`,
e as permissões **Send Messages**, **Embed Links** e **Attach Files**. Abra a URL
gerada e adicione o bot ao seu servidor.

**2. Rodar.**

| | |
|---|---|
| Windows | dois cliques em `start.bat` |
| Linux / Mac | `./start.sh` |

Na primeira vez, o inicializador cria o ambiente (`.venv`), instala o que
precisa e abre o `.env` para você colar o token. Das próximas vezes ele só
liga o bot. Quando uma atualização mudar as dependências, ele reinstala sozinho.

<details>
<summary>Rodar na mão</summary>

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # cole o token no .env
python bot.py
```
</details>

### Configuração (`.env`)

| Variável | |
|---|---|
| `DISCORD_TOKEN` | Token do bot. Obrigatório. |
| `CONTATO` | Seu e-mail, opcional. O Crossref atende mais rápido quem se identifica. |
| `SERVIDOR_TESTE` | ID de um servidor, opcional. Os comandos aparecem nele na hora, em vez de levar alguns minutos. |

Ajustes menores, como a cor da ficha e o tempo de espera das páginas, ficam em
[`config.py`](config.py).

## Por dentro

```
bot.py               liga o bot e registra os comandos
config.py            ajustes
src/
  formatter.py       as regras da NBR 6023 (sem rede, sem Discord)
  metadata.py        Crossref + leitura da página
  cogs/referencia.py o /referencia, a ficha e os botões
tests/               casos da norma e páginas de exemplo (sem acessar a internet)
```

O formatador gera a referência como uma sequência de trechos `(texto, negrito)`.
Esses mesmos trechos viram texto puro, markdown do Discord ou RTF, então os três
formatos nunca discordam entre si.

Ele é determinístico de propósito. A ABNT é uma regra fixa, e uma regra fixa se
resolve com código que dá sempre a mesma resposta e que tem teste.

```bash
pip install -r requirements.txt pytest
python -m pytest
```

Os testes cobrem nomes (partículas, agnomes, nomes já invertidos), cada tipo de
documento, a entrada por título, título terminado em "?", o *et al.*, o RTF com
acentos, páginas em ISO-8859-1 (comuns em sites brasileiros antigos), as tags
`citation_*` com vários autores e as mensagens de erro.

## Limites conhecidos

- Sites que bloqueiam leitura automática não abrem. Para artigos, o DOI quase
  sempre resolve.
- Nomes estrangeiros com mais de um sobrenome (espanhóis, por exemplo) podem
  precisar do **Corrigir**.
- Eventos (anais, congressos), teses e normas técnicas ainda saem no formato de
  página da web ou de capítulo.

## Próximos passos

- `/lista`: juntar várias referências em ordem alfabética num único .rtf.
- Teses, dissertações e trabalhos em eventos.
- APA e Vancouver.
