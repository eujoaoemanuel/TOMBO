<p align="center"><img src="docs/banner.png" alt="TOMBO — ficha de referência ABNT" width="860"></p>

**TOMBO** transforma um link, DOI, ISBN ou título de artigo numa referência no
padrão **ABNT NBR 6023:2018**, com o negrito no lugar certo, pronta para a lista
de referências do TCC, artigo ou dissertação. Funciona de três jeitos, e só um
precisa de Discord:

| | |
|---|---|
| **App para computador** | instalador para Windows, ou `python app.py` |
| **No navegador** | dois cliques em `navegador.bat` (ou `./navegador.sh`): a mesma tela em `http://127.0.0.1:8765`, sem instalar o app |
| **Bot de Discord** | `/referencia` no seu servidor |

Nos três, tudo roda na sua máquina, sem mensalidade e sem conta em lugar nenhum.

<sub><b>TOMBO</b> = <b>T</b>radutor de <b>O</b>rigens para o <b>M</b>odelo <b>B</b>ibliográfico <b>O</b>ficial.
E, de quebra, "tombo" é o número de registro que a biblioteca dá a cada obra do
acervo — o que se faz antes de ela ir para a ficha do catálogo.</sub>

```
/referencia link: 10.1590/0102-311x00012345
```

```
SOUZA, Maria de; LIMA, João Pedro. Indicador composto de risco para arboviroses.
Cadernos de Saúde Pública, v. 40, n. 2, p. e00012345, fev. 2024.
DOI: https://doi.org/10.1590/0102-311x00012345. Disponível em: https://doi.org/10.1590/0102-311x00012345.
Acesso em: 14 dez. 2026.
```

> **Confira antes de entregar.** O TOMBO monta a referência a partir do que a
> fonte publica, e fontes erram, escondem dados ou bloqueiam a leitura. Ele
> ajuda, mas não substitui a conferência: a responsabilidade pelas referências
> é de quem assina o trabalho. Compare cada uma com a fonte e com a NBR 6023
> antes de usar. Os casos em que ele mais erra estão em
> [Limites conhecidos](#limites-conhecidos).

---

## O que ele lê

| Você cola | Ele consulta | Sai como |
|---|---|---|
| DOI ou link de artigo | Crossref; se não achar, o próprio doi.org (DataCite, Zenodo…) | artigo, capítulo, livro, tese |
| ISBN (`978-…`) | Open Library; se faltar algo, Google Books | livro (sem "Disponível em") |
| Link do YouTube ou Vimeo | oEmbed + dados da página | vídeo, com duração e canal |
| Link da Wikipédia | API da Wikipédia (data da versão lida) | verbete |
| Link de repositório de teses | tags `citation_dissertation_*` | tese, dissertação, TCC |
| Link de PDF | DOI da 1ª página; senão, metadados do arquivo | conforme o caso |
| Qualquer outra página | `citation_*`, JSON-LD, Open Graph, Dublin Core, `<time>`, assinatura | página da web |
| Título de artigo | busca no Crossref, **só aceita título quase idêntico** | artigo |

Se o site **bloquear** a leitura, sai uma ficha parcial com o endereço e um
aviso, em vez de um erro — é só completar no **Corrigir**.

## O que ele resolve

**Cada tipo no seu formato.** Página, artigo, livro, capítulo, trabalho
acadêmico, vídeo e verbete saem diferentes, como a norma pede. O negrito vai no
título do site ou do livro, mas no artigo vai no **nome da revista**, no
capítulo vai no **título do livro** e no verbete vai na **obra** (WIKIPÉDIA).
Errar isso é o erro mais comum de quem faz referência na mão.

**Os casos chatos da norma:**
- Sem autor pessoal, entra a instituição em caixa alta (MINISTÉRIO DA SAÚDE).
- Sem autor nenhum, a entrada é pelo título, com a primeira palavra em caixa
  alta e sem negrito (CALENDÁRIO nacional de vacinação). Vídeo e verbete entram
  sempre pelo título.
- Partículas ficam com o prenome (COSTA, Lúcia da), e agnomes ficam com o
  sobrenome (ALCÂNTARA NETO, Pedro de).
- Mais de três autores viram *et al.*.
- Meses saem abreviados como a ABNT quer (maio não abrevia).
- Livro sem local ou editora recebe [S. l.] e [s. n.]; o que não está na fonte
  vai entre colchetes.

**O negrito chega ao Word.** O botão **Baixar .rtf** gera um arquivo que abre no
Word, LibreOffice ou Google Docs com o negrito e os acentos no lugar, em Times
12. É só copiar e colar.

<p align="center"><img src="docs/rtf-no-editor.png" alt="Arquivo .rtf aberto no editor" width="720"></p>
<sub align="center">O .rtf gerado pelo bot, aberto no LibreOffice.</sub>

**Ele diz o que não encontrou.** Se faltar autor, data, local ou editora, a ficha
avisa. O botão **Corrigir** abre um formulário para completar à mão, e a
referência é refeita na hora. Só quem pediu a referência pode corrigir a ficha.

**Erros em português, não em código.** "O site demorou mais de 15 s para
responder." em vez de `ReadTimeout`.

## O app para computador

<p align="center"><img src="docs/app.png" alt="TOMBO no computador: a ficha à esquerda, a gaveta à direita" width="100%"></p>

O mesmo TOMBO, numa janela:

- **Catalogar**: cole a fonte, a ficha aparece com o negrito no lugar.
- **Copiar** leva o negrito junto: cole direto no Word ou no Google Docs.
- **Gaveta**: guarde as referências do trabalho. Elas ficam **em ordem
  alfabética** (como a lista final pede), salvas no seu computador, e saem todas
  de uma vez em **Copiar tudo** ou **Exportar .rtf**.
- **Corrigir** abre os campos para completar à mão.

### IA local (opcional)

<p align="center"><img src="docs/app-ia.png" alt="Baixando a IA local" width="70%"></p>

Algumas páginas não publicam nenhum metadado: o autor está só escrito no texto
("Por Carla Nunes"), a data também. Para essas, o app pode usar uma **IA pequena
que roda no seu computador** — sem mensalidade, sem mandar nada para fora.

- Um clique baixa o motor ([llama.cpp](https://github.com/ggml-org/llama.cpp),
  versão para CPU) e o modelo
  [Qwen2.5 1.5B Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF)
  (cerca de 1,1 GB, uma vez só). Não precisa de placa de vídeo.
- **Ela só pode apontar, não escrever.** Cada valor que ela devolve tem que
  existir letra por letra no texto da página; o resto é descartado. Assim ela
  acha um autor escrito no meio do texto, mas não consegue inventar um.
- Ela só preenche o que a página deixou em branco, e a ficha mostra
  "+ IA local" na origem dos dados.
- Já usa Ollama ou LM Studio? Aponte `TOMBO_IA_URL` para ele e pule o download.

O bot do Discord também usa a IA local se `TOMBO_IA_URL` estiver no `.env`.

### Instalar no Windows

Baixe o `TOMBO-Setup-x.y.z.exe` na página de **Releases** e siga o instalador.
Ele instala só para o seu usuário (não pede administrador), cria o atalho no
Menu Iniciar e, se você marcar, já baixa a IA local no fim. A gaveta fica em
`%APPDATA%\Tombo` e não é apagada ao desinstalar.

> O instalador é gerado pelo GitHub Actions a cada versão
> ([`app-windows.yml`](.github/workflows/app-windows.yml)). Ele usa o WebView2,
> que já vem no Windows 10 e 11 atualizados.

Rodar do código, em qualquer sistema:

```bash
pip install -r requirements-app.txt
python app.py
```

### No navegador, sem instalar o app

`navegador.bat` (Windows) ou `./navegador.sh` abre **a mesma tela** no seu
navegador, em `http://127.0.0.1:8765`. Serve para quem não pode instalar
programas (computador da faculdade, por exemplo) ou usa Linux. A gaveta é a
mesma do app, então o que você guarda num aparece no outro.

Por baixo, [`navegador.py`](tombo/app/navegador.py) é um servidor pequeno, só
da biblioteca padrão do Python, que chama exatamente as mesmas funções da
janela. Ele foi feito para não virar uma porta aberta:

- escuta só em `127.0.0.1` — ninguém na rede alcança;
- cada vez que abre, gera um **token** que só vai dentro da página. Toda chamada
  precisa dele, e outro site aberto no navegador não consegue ler a página para
  pegá-lo;
- recusa pedidos cujo `Host` não seja `127.0.0.1`/`localhost`, o que barra o
  truque de *DNS rebinding* (um domínio de fora apontando para a sua máquina);
- só aceita os métodos de uma lista fechada, e corpos de até 1 MB.

O **Exportar .rtf** vira um download normal do navegador. Opções:
`--porta 9000` e `--sem-abrir`.

```bash
pip install -r requirements.txt
python navegador.py
```

## O bot do Discord

Cada resposta é uma ficha com:

- a referência pronta, com o negrito aplicado;
- o **tipo** reconhecido, **de onde vieram os dados** (Crossref, DataCite,
  Open Library, YouTube, a página, o PDF…) e a **data de acesso**;
- um aviso **Revisar antes de usar** quando falta algum dado;
- um aviso **Atenção** quando o site bloqueou a leitura;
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
| `CONTATO` | Seu e-mail, opcional. Crossref e Open Library atendem mais rápido quem se identifica. |
| `SERVIDOR_TESTE` | ID de um servidor, opcional. Os comandos aparecem nele na hora, em vez de levar alguns minutos. |
| `TOMBO_IA_URL` | Endereço de uma IA local (llama-server, Ollama, LM Studio), opcional. Vazio = desligada. |
| `TOMBO_IA_MODELO` | Nome do modelo nesse servidor, se ele pedir (Ollama pede). |

Ajustes menores, como a cor da ficha e o tempo de espera das páginas, ficam em
[`tombo/config.py`](tombo/config.py).

## Por dentro

```
bot.py                  liga o bot do Discord
app.py                  abre o app de mesa
navegador.py            abre a mesma tela no navegador (127.0.0.1)
tombo/
  abnt.py               as regras da NBR 6023 (sem rede, sem interface)
  extrair.py            decide qual fonte consultar para cada entrada
  fontes/               doi.py · livro.py · midia.py · pagina.py (HTML e PDF)
  ia.py                 IA local opcional, com a regra do "só o que está escrito"
  edicao.py             o que bot e app compartilham para mostrar e corrigir
  bot/cartao.py         o /referencia, a ficha e os botões do Discord
  app/                  a janela (pywebview), o modo navegador, a gaveta e o motor da IA local
installer/              PyInstaller + Inno Setup
tests/                  casos da norma e respostas reais de cada API (sem acessar a internet)
```

O formatador gera a referência como uma sequência de trechos `(texto, negrito)`.
Esses mesmos trechos viram texto puro, markdown do Discord ou RTF, então os três
formatos nunca discordam entre si.

A formatação é determinística de propósito. A ABNT é uma regra fixa, e uma regra
fixa se resolve com código que dá sempre a mesma resposta e que tem teste. A IA,
quando ligada, só ajuda a *encontrar* os dados na página — nunca a formatar.

```bash
pip install -r requirements.txt pytest
python -m pytest
```

Os testes cobrem nomes (partículas, agnomes, nomes já invertidos), cada tipo de
documento, a entrada por título, o *et al.*, o RTF com acentos, páginas em
ISO-8859-1 (comuns em sites brasileiros antigos), DOI do DataCite, ISBN com
dígito verificador, YouTube, Wikipédia, PDF com e sem DOI, repositório de teses,
busca por título que **recusa** resultado parecido, a IA que **não consegue**
inventar autor, a gaveta, as mensagens de erro e o modo navegador (sem token,
com token errado ou com `Host` de fora, nada passa).

## Limites conhecidos

Por isso toda ficha vem com *Confira com a fonte antes de usar*.

- Sites que bloqueiam leitura automática só rendem o endereço; o resto é no
  **Corrigir**. Para artigos, o DOI quase sempre resolve.
- Nomes estrangeiros com mais de um sobrenome (espanhóis, por exemplo) podem
  precisar do **Corrigir**.
- Trabalhos em eventos (anais) e normas técnicas ainda saem no formato de
  capítulo ou de página.
- Livros brasileiros nem sempre estão no Open Library ou no Google Books.
- A IA local é lenta em computadores mais antigos (alguns segundos por página).

## Próximos passos

- `/lista` no Discord: juntar várias referências em ordem alfabética num .rtf
  (o app já faz isso pela gaveta).
- Trabalhos em eventos e normas técnicas.
- APA e Vancouver.
- Instalador para macOS.
