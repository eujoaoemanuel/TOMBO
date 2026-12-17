"""Referências no padrão ABNT NBR 6023:2018.

Sete tipos de documento, cada um com o destaque (negrito) no lugar que a norma pede:

  página/site  SOBRENOME, Nome. **Título**. Nome do site, data. Disponível em: URL. Acesso em: data.
  artigo       SOBRENOME, Nome. Título do artigo. **Periódico**, v. 1, n. 2, p. 3-4, ano. DOI: …
  livro        SOBRENOME, Nome. **Título**: subtítulo. Local: Editora, ano.
  capítulo     SOBRENOME, Nome. Título. In: ORGANIZADOR, N. (org.). **Livro**. Local: Editora, ano. p. 1-9.
  acadêmico    SOBRENOME, Nome. **Título**. 2020. Dissertação (Mestrado em X) – Universidade, Local, 2020.
  vídeo        TÍTULO do vídeo. [S. l.: s. n.], 2021. 1 vídeo (12 min). Publicado pelo canal X.
  verbete      VERBETE. In: **WIKIPÉDIA**: a enciclopédia livre. [San Francisco, CA: Wikimedia Foundation], data.

Sem autor pessoal entra a instituição (em caixa alta); sem nenhum autor, a entrada
é pelo título, com a primeira palavra em caixa alta e sem negrito.

O texto sai como uma lista de trechos ``(texto, negrito)``; daí viram texto puro,
markdown do Discord ou RTF (que preserva o negrito ao colar no Word).
Este módulo não faz rede nem fala com o Discord.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

MESES = {1: "jan.", 2: "fev.", 3: "mar.", 4: "abr.", 5: "maio", 6: "jun.",
         7: "jul.", 8: "ago.", 9: "set.", 10: "out.", 11: "nov.", 12: "dez."}

PARTICULAS = {"da", "de", "do", "das", "dos", "e", "di", "du", "van", "von", "der", "del", "la", "le"}
AGNOMES = {"filho", "filha", "neto", "neta", "sobrinho", "sobrinha", "júnior", "junior", "jr"}

TIPOS = {"site": "página da web", "artigo": "artigo de periódico", "livro": "livro",
         "capitulo": "capítulo de livro", "academico": "trabalho acadêmico", "video": "vídeo",
         "verbete": "verbete de enciclopédia"}


# ──────────────────────────────────────────────────────────────── autores

@dataclass(frozen=True)
class Autor:
    sobrenome: str
    prenomes: str = ""

    @classmethod
    def de_nome(cls, nome: str) -> Autor:
        """'João da Silva Filho' -> Autor('Silva Filho', 'João da').

        A norma usa o último sobrenome; agnomes (Filho, Neto, Júnior) vão junto com ele
        e partículas (da, de, dos) ficam com os prenomes.
        """
        nome = re.sub(r"\s+", " ", nome.strip().strip(",;"))
        if "," in nome:                                    # já veio "Silva, João"
            sob, pre = (p.strip() for p in nome.split(",", 1))
            return cls(sob, pre)
        partes = nome.split(" ")
        if len(partes) == 1:
            return cls(partes[0])
        fim = len(partes) - 1
        if partes[fim].lower().strip(".") in AGNOMES and fim >= 2:
            fim -= 1
        return cls(" ".join(partes[fim:]), " ".join(partes[:fim]))

    @classmethod
    def de_partes(cls, sobrenome: str, prenomes: str = "") -> Autor:
        """Sobrenome que chega com partícula ('da Costa', 'van Gogh') -> 'Costa', 'Lúcia da'.

        Na entrada ABNT a partícula fica com os prenomes: COSTA, Lúcia da.
        """
        partes = sobrenome.split()
        movidas = []
        while len(partes) > 1 and partes[0].lower() in PARTICULAS:
            movidas.append(partes.pop(0))
        return cls(" ".join(partes), " ".join([prenomes, *movidas]).strip())

    def abnt(self) -> str:
        sob = self.sobrenome.upper()
        return f"{sob}, {self.prenomes}" if self.prenomes else sob

    def abreviado(self) -> str:
        """'SILVA, J. da' — usado para organizadores de livro."""
        iniciais = " ".join(p if p.lower() in PARTICULAS else f"{p[0]}." for p in self.prenomes.split())
        return f"{self.sobrenome.upper()}, {iniciais}" if iniciais else self.sobrenome.upper()


# ──────────────────────────────────────────────────────────────── referência

@dataclass
class Referencia:
    url: str | None = None
    tipo: str = "site"                      # um dos TIPOS
    titulo: str | None = None
    subtitulo: str | None = None
    autores: list[Autor] = field(default_factory=list)
    instituicao: str | None = None          # autor institucional, quando não há pessoa
    veiculo: str | None = None              # site, periódico ou título do livro (no capítulo)
    organizadores: list[Autor] = field(default_factory=list)
    local: str | None = None
    editora: str | None = None
    volume: str | None = None
    numero: str | None = None
    paginas: str | None = None
    data: date | None = None
    precisao: str = "ano"                   # "dia" | "mes" | "ano": quanto da data é conhecido
    doi: str | None = None
    acesso: date | None = None
    grau: str | None = None                 # acadêmico: "Dissertação (Mestrado em Saúde Pública)"
    canal: str | None = None                # vídeo: quem publicou
    duracao: int | None = None              # vídeo: segundos
    imprenta_inferida: bool = False         # local/editora não estão na fonte: vão entre colchetes
    fonte: str = "página"                   # de onde vieram os dados (Crossref, DataCite, PDF, página…)
    aviso: str | None = None                # algo que quem pediu precisa saber (site bloqueou, etc.)

    def faltando(self) -> list[str]:
        falta = []
        if not (self.autores or self.instituicao) and self.tipo not in ("video", "verbete"):
            falta.append("autor")
        if not self.titulo:
            falta.append("título")
        if not self.data:
            falta.append("data de publicação")
        if self.tipo in ("livro", "capitulo"):
            if not self.local:
                falta.append("local")
            if not self.editora:
                falta.append("editora")
        if self.tipo == "academico":
            if not self.grau:
                falta.append("tipo do trabalho (tese, dissertação…)")
            if not self.veiculo:
                falta.append("instituição")
        return falta


Trecho = tuple[str, bool]


def data_abnt(d: date, precisao: str = "dia") -> str:
    if precisao == "dia":
        return f"{d.day} {MESES[d.month]} {d.year}"
    if precisao == "mes":
        return f"{MESES[d.month]} {d.year}"
    return str(d.year)


def duracao_abnt(segundos: int) -> str:
    """3723 -> '1 h 2 min'; 754 -> '12 min 34 s'; 45 -> '45 s'."""
    h, resto = divmod(int(segundos), 3600)
    m, s = divmod(resto, 60)
    if h:
        return f"{h} h {m} min" if m else f"{h} h"
    if m:
        return f"{m} min {s} s" if s and m < 10 else f"{m} min"
    return f"{s} s"


def _ponto(texto: str) -> str:
    """Fecha a frase com ponto, sem duplicar nem atropelar ? e !."""
    texto = texto.strip()
    return texto if texto.endswith((".", "?", "!")) else texto + "."


def _limpa(texto: str | None) -> str | None:
    if not texto:
        return None
    texto = re.sub(r"<[^>]+>", "", texto)                 # Crossref traz <i>, <sub>…
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto.rstrip(".") or None


def _autoria(ref: Referencia) -> str | None:
    if ref.autores:
        if len(ref.autores) > 3:
            return f"{ref.autores[0].abnt()} et al."
        return "; ".join(a.abnt() for a in ref.autores)
    if ref.instituicao:
        return ref.instituicao.upper()
    return None


def _titulo_entrada(titulo: str) -> str:
    """Entrada pelo título: primeira palavra em caixa alta ('COMO fazer referências')."""
    primeira, _, resto = titulo.partition(" ")
    artigos = {"a", "o", "as", "os", "um", "uma", "uns", "umas", "the", "an"}
    if primeira.lower() in artigos and resto:            # artigo inicial sobe junto com a palavra seguinte
        segunda, _, resto = resto.partition(" ")
        primeira = f"{primeira} {segunda}"
    return f"{primeira.upper()} {resto}".strip()


def trechos(ref: Referencia) -> list[Trecho]:
    """A referência como trechos (texto, negrito)."""
    out: list[Trecho] = []
    add = out.append
    titulo = _limpa(ref.titulo) or "[Título não identificado]"
    subtitulo = _limpa(ref.subtitulo)
    veiculo = _limpa(ref.veiculo)
    autoria = _autoria(ref)

    if ref.tipo in ("video", "verbete"):     # entram sempre pelo título (NBR 6023, 7.13 e 7.4.3)
        autoria = None

    # 1. autoria ou entrada pelo título
    if autoria:
        add((_ponto(autoria) + " ", False))
    principal_destacado = ref.tipo in ("site", "livro", "academico") and autoria is not None
    if autoria is None and ref.titulo:
        titulo = _titulo_entrada(titulo)

    # 2. título (e subtítulo, nunca em negrito)
    if principal_destacado:
        add((titulo, True))
    else:
        add((titulo, False))
    fim = subtitulo or titulo
    add(((f": {subtitulo}" if subtitulo else "") + (" " if fim.endswith(("?", "!")) else ". "), False))

    # 3. o resto, por tipo
    if ref.tipo == "artigo":
        if veiculo:
            add((veiculo, True))
            partes = [x for x in (
                ref.local,
                f"v. {ref.volume}" if ref.volume else None,
                f"n. {ref.numero}" if ref.numero else None,
                f"p. {ref.paginas}" if ref.paginas else None,
                data_abnt(ref.data, "mes" if ref.precisao == "dia" else ref.precisao) if ref.data else None,
            ) if x]
            add(((", " + ", ".join(partes)) if partes else "", False))
            add((". ", False))
        elif ref.data:
            add((data_abnt(ref.data, "ano") + ". ", False))
    elif ref.tipo == "capitulo":
        add(("In: ", False))
        if ref.organizadores:
            orgs = "; ".join(o.abreviado() for o in ref.organizadores[:3])
            add((f"{orgs}{' et al.' if len(ref.organizadores) > 3 else ''} (org.). ", False))
        add((veiculo or "[Título do livro não identificado]", True))
        add((". " + _imprenta(ref), False))
        if ref.paginas:
            add((f" p. {ref.paginas}.", False))
        add((" ", False))
    elif ref.tipo == "livro":
        add((_imprenta(ref) + " ", False))
    elif ref.tipo == "academico":
        ano = str(ref.data.year) if ref.data else "[s. d.]"
        vinculo = ", ".join(x for x in (veiculo, ref.local, ano) if x)
        add((f"{ano}. {ref.grau or '[Tipo do trabalho]'} – {vinculo}. ", False))
    elif ref.tipo == "video":
        sl = "[S. l.: s. n.]"
        ano = str(ref.data.year) if ref.data else "[s. d.]"
        add((f"{sl}, {ano}. 1 vídeo" + (f" ({duracao_abnt(ref.duracao)})" if ref.duracao else "") + ". ", False))
        if ref.canal:
            add((f"Publicado pelo canal {_limpa(ref.canal)}. ", False))
    elif ref.tipo == "verbete":
        add(("In: ", False))
        obra, _, sub = (veiculo or "[Obra não identificada]").partition(":")
        add((obra.strip().upper(), True))
        add(((f": {sub.strip()}" if sub else "") + ". ", False))
        imprenta = f"{ref.local or 'S. l.'}: {ref.editora or 's. n.'}"
        add(((f"[{imprenta}]" if ref.imprenta_inferida else imprenta) + (
            f", {data_abnt(ref.data, ref.precisao)}" if ref.data else "") + ". ", False))
    else:  # site
        if veiculo and veiculo.lower() != (autoria or "").lower().rstrip("."):
            sep = ", " if ref.data else ". "
            add((veiculo + sep, False))
        if ref.data:
            add((data_abnt(ref.data, ref.precisao) + ". ", False))

    # 4. localização online
    if ref.doi:
        add((f"DOI: https://doi.org/{ref.doi}. ", False))
    if ref.url:
        add((f"Disponível em: {ref.url}. ", False))
        add((f"Acesso em: {data_abnt(ref.acesso or date.today())}.", False))

    return _junta(out)


def _imprenta(ref: Referencia) -> str:
    local = ref.local or "[S. l.]"
    editora = ref.editora or "[s. n.]"
    ano = str(ref.data.year) if ref.data else "[s. d.]"
    return f"{local}: {editora}, {ano}."


def _junta(partes: list[Trecho]) -> list[Trecho]:
    """Funde trechos vizinhos com o mesmo estilo e tira espaços sobrando no fim."""
    out: list[Trecho] = []
    for texto, negrito in partes:
        if not texto:
            continue
        if out and out[-1][1] == negrito:
            out[-1] = (out[-1][0] + texto, negrito)
        else:
            out.append((texto, negrito))
    if out:
        out[-1] = (out[-1][0].rstrip(), out[-1][1])
    return [(re.sub(r"\.\.(?!\.)", ".", t).replace("  ", " "), n) for t, n in out]


# ──────────────────────────────────────────────────────────────── saídas

def texto(ref: Referencia) -> str:
    return "".join(t for t, _ in trechos(ref))


def markdown(ref: Referencia) -> str:
    def md(t: str) -> str:
        return re.sub(r"([*_~`|>\\])", r"\\\1", t)
    out = []
    for t, negrito in trechos(ref):
        if negrito:
            core = t.strip()
            lead, trail = t[: len(t) - len(t.lstrip())], t[len(t.rstrip()):]
            out.append(f"{lead}**{md(core)}**{trail}")
        else:
            out.append(md(t))
    return "".join(out)


def rtf(refs: list[Referencia]) -> str:
    """Documento RTF: abre no Word/LibreOffice/Google Docs com o negrito no lugar.

    Fonte Times New Roman 12, espaçamento simples, alinhado à esquerda — como a NBR 6023 pede
    para a lista de referências.
    """
    def esc(s: str) -> str:
        out = []
        for ch in s:
            if ch in "\\{}":
                out.append("\\" + ch)
            elif ord(ch) < 128:
                out.append(ch)
            else:
                code = ord(ch)
                out.append(f"\\u{code if code < 32768 else code - 65536}?")
        return "".join(out)

    corpo = []
    for ref in refs:
        partes = [f"{{\\b {esc(t)}}}" if n else esc(t) for t, n in trechos(ref)]
        corpo.append("{\\pard\\ql\\sa240\\sl240\\slmult1 " + "".join(partes) + "\\par}")
    return ("{\\rtf1\\ansi\\ansicpg1252\\deff0{\\fonttbl{\\f0\\froman Times New Roman;}}"
            "\\f0\\fs24\n" + "\n".join(corpo) + "\n}")
