"""IA local (opcional) para páginas que não publicam metadados.

Fala com qualquer servidor compatível com a API da OpenAI rodando na sua máquina:
o ``llama-server`` do llama.cpp, o Ollama ou o LM Studio.
Nada sai do seu computador e não há custo por uso.

A regra que torna isso seguro para referência bibliográfica: **a IA só pode apontar,
não escrever.** Cada valor que ela devolve precisa existir, letra por letra, no texto da
página. O que não estiver lá é descartado. Assim ela pode achar "Por Maria Souza" no
meio do texto, mas não consegue inventar um autor.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import replace

import requests

from . import config
from .abnt import Autor, Referencia
from .fontes.comum import data_de

log = logging.getLogger("tombo.ia")

PEDIDO = """Você lê o começo de uma página da web e copia dela os dados para uma referência bibliográfica.
Responda só com JSON: {"titulo": "...", "autores": ["..."], "veiculo": "...", "data": "..."}.
Regras:
- Copie os trechos EXATAMENTE como aparecem no texto, sem traduzir, corrigir ou completar.
- "autores" são pessoas que assinam o texto; sem assinatura, use [].
- "veiculo" é o nome do site, jornal ou revista, se aparecer.
- "data" é a data de publicação como está escrita no texto.
- Se não encontrar um dado, use "" (ou [] para autores). Nunca invente."""


def _normal(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def _esta_no_texto(valor: str, texto: str) -> bool:
    return bool(valor) and len(valor) >= 2 and _normal(valor) in _normal(texto)


def disponivel() -> bool:
    return bool(config.IA_URL)


def perguntar(texto: str) -> dict:
    """Manda o texto para o servidor local e devolve o JSON (ou {} se algo falhar)."""
    try:
        r = requests.post(
            config.IA_URL.rstrip("/") + "/v1/chat/completions",
            json={"model": config.IA_MODELO, "temperature": 0, "max_tokens": 300,
                  "response_format": {"type": "json_object"},
                  "messages": [{"role": "system", "content": PEDIDO},
                               {"role": "user", "content": texto[:6000]}]},
            timeout=config.IA_TIMEOUT)
        r.raise_for_status()
        bruto = r.json()["choices"][0]["message"]["content"]
        return json.loads(bruto[bruto.find("{"): bruto.rfind("}") + 1])
    except (requests.RequestException, KeyError, IndexError, ValueError) as e:
        log.info("IA local indisponível ou resposta ilegível: %s", e)
        return {}


def completar(ref: Referencia, texto: str, perguntar_ia=None) -> Referencia:
    """Preenche só os campos vazios, e só com trechos que existem no texto da página."""
    if perguntar_ia is None:
        if not disponivel():
            return ref
        perguntar_ia = perguntar
    if not texto:
        return ref
    falta_autor = not (ref.autores or ref.instituicao)
    if ref.titulo and not falta_autor and ref.data:
        return ref
    resposta = perguntar_ia(texto)
    novos: dict = {}
    titulo = str(resposta.get("titulo") or "").strip()
    if not ref.titulo and _esta_no_texto(titulo, texto):
        novos["titulo"] = titulo
    if falta_autor:
        autores = [a.strip() for a in resposta.get("autores") or [] if isinstance(a, str)]
        aceitos = [Autor.de_nome(a) for a in autores if _esta_no_texto(a, texto) and len(a) <= 60]
        if aceitos:
            novos["autores"] = aceitos
    data_txt = str(resposta.get("data") or "").strip()
    if not ref.data and _esta_no_texto(data_txt, texto):
        data, precisao = data_de(_data_pt(data_txt))
        if data:
            novos["data"], novos["precisao"] = data, precisao
    veiculo = str(resposta.get("veiculo") or "").strip()
    if veiculo and _esta_no_texto(veiculo, texto) and (not ref.veiculo or "." in ref.veiculo):
        novos["veiculo"] = veiculo                     # troca 'site.com.br' pelo nome do veículo
    if not novos:
        return ref
    return replace(ref, **novos, fonte=f"{ref.fonte} + IA local")


MESES_PT = {"janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3, "abril": 4, "maio": 5, "junho": 6,
            "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12,
            "jan": 1, "fev": 2, "mar": 3, "abr": 4, "jun": 6, "jul": 7, "ago": 8, "set": 9, "out": 10,
            "nov": 11, "dez": 12}


def _data_pt(texto: str) -> str:
    """'5 de março de 2024' / '05/03/2024 às 10h' -> '2024-03-05' (o resto fica com data_de)."""
    t = texto.lower()
    m = re.search(r"(\d{1,2})\s*(?:de\s+)?([a-zç]{3,9})\.?\s*(?:de\s+)?(\d{4})", t)
    if m and m.group(2) in MESES_PT:
        return f"{m.group(3)}-{MESES_PT[m.group(2)]:02d}-{int(m.group(1)):02d}"
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", t)
    if m:
        return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    return texto
