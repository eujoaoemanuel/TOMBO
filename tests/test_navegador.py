"""O modo navegador: a página sai com o token, e a API só responde a quem o tem."""

import http.client
import json
import threading

import pytest

from tombo.app import navegador


class ApiFalsa:
    """Só o que o servidor chama; nada de rede nem gaveta de verdade."""

    def listar(self):
        return [{"id": "a1", "texto": "ASSIS, Machado de. Dom Casmurro."}]

    def referencia(self, entrada):
        return {"ok": True, "ficha": {"texto": f"lido: {entrada}"}}

    def apagar_tudo(self):                       # existe, mas não está em PUBLICOS
        raise AssertionError("não devia ser chamado")


@pytest.fixture
def servidor():
    s = navegador.criar_servidor(ApiFalsa(), porta=0)
    t = threading.Thread(target=s.serve_forever, daemon=True)
    t.start()
    yield s
    s.shutdown()
    s.server_close()


def pedir(s, metodo, caminho, corpo=None, token=None, host=None):
    porta = s.server_address[1]
    c = http.client.HTTPConnection("127.0.0.1", porta, timeout=5)
    cab = {"Host": host or f"127.0.0.1:{porta}", "Content-Type": "application/json"}
    if token:
        cab["X-Tombo-Token"] = token
    c.request(metodo, caminho, body=json.dumps(corpo).encode() if corpo is not None else None, headers=cab)
    r = c.getresponse()
    return r.status, r.read()


def test_pagina_sai_com_o_token(servidor):
    status, corpo = pedir(servidor, "GET", "/")
    assert status == 200
    assert f'<meta name="tombo-token" content="{servidor.token}">'.encode() in corpo


def test_fontes_sao_servidas_e_nada_fora_delas(servidor):
    assert pedir(servidor, "GET", "/fontes/courier-prime-latin-400-normal.woff2")[0] == 200
    assert pedir(servidor, "GET", "/fontes/../janela.py")[0] == 404
    assert pedir(servidor, "GET", "/../../app.py")[0] == 404


def test_api_responde_com_o_token(servidor):
    status, corpo = pedir(servidor, "POST", "/api/referencia", {"args": ["10.1038/nature14539"]}, servidor.token)
    assert status == 200
    assert json.loads(corpo)["ficha"]["texto"] == "lido: 10.1038/nature14539"


def test_sem_token_ou_com_token_errado_nao_passa(servidor):
    assert pedir(servidor, "POST", "/api/listar", {"args": []})[0] == 403
    assert pedir(servidor, "POST", "/api/listar", {"args": []}, token="chute")[0] == 403


def test_host_de_fora_e_barrado_mesmo_com_token(servidor):
    # DNS rebinding: um domínio externo apontando para 127.0.0.1 chega com outro Host.
    assert pedir(servidor, "GET", "/", host="site-malicioso.com")[0] == 403
    assert pedir(servidor, "POST", "/api/listar", {"args": []}, servidor.token, host="site-malicioso.com")[0] == 403


def test_so_os_metodos_publicos(servidor):
    assert pedir(servidor, "POST", "/api/apagar_tudo", {"args": []}, servidor.token)[0] == 404
    assert pedir(servidor, "POST", "/api/__init__", {"args": []}, servidor.token)[0] == 404


def test_argumentos_errados_viram_400(servidor):
    assert pedir(servidor, "POST", "/api/referencia", {"args": "não é lista"}, servidor.token)[0] == 400
    assert pedir(servidor, "POST", "/api/referencia", {"args": []}, servidor.token)[0] == 400


def test_rtf_no_navegador_vem_na_resposta(tmp_path, monkeypatch):
    from datetime import date

    from tombo.abnt import Autor, Referencia
    from tombo.app import gaveta as mod_gaveta
    from tombo.app import motor_ia
    monkeypatch.setattr(mod_gaveta, "pasta_de_dados", lambda: tmp_path)
    monkeypatch.setattr(motor_ia, "pasta_de_dados", lambda: tmp_path)
    api = navegador.ApiNavegador()
    assert api.exportar_rtf() == {"ok": False, "erro": "A gaveta está vazia."}
    livro = Referencia(titulo="Dom Casmurro", autores=[Autor("Assis", "Machado de")], data=date(1899, 1, 1))
    api._gaveta.guardar(livro)
    r = api.exportar_rtf()
    assert r["ok"] and r["nome"] == "referencias.rtf" and r["rtf"].startswith("{\\rtf1")
