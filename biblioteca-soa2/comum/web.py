import requests
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from comum.config import url


class ErroAPI(Exception):
    def __init__(self, mensagem, status=400):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.status = status


def criar_app(nome):
    app = Flask(nome)
    app.json.ensure_ascii = False

    @app.errorhandler(ErroAPI)
    def erro_api(erro):
        return jsonify(erro=erro.mensagem), erro.status

    @app.errorhandler(HTTPException)
    def erro_http(erro):
        return jsonify(erro=erro.description), erro.code

    @app.get("/saude")
    def saude():
        return jsonify(servico=nome, status="ok")

    return app


def corpo_json():
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict):
        raise ErroAPI("Envie um objeto JSON no corpo da requisição.")
    return dados


def texto(dados, campo):
    valor = dados.get(campo)
    if not isinstance(valor, str) or not valor.strip():
        raise ErroAPI(f"O campo '{campo}' é obrigatório e deve ser um texto.")
    return valor.strip()


def inteiro_positivo(dados, campo):
    valor = dados.get(campo)
    if type(valor) is not int or not 0 < valor < 1_000_000_000:
        raise ErroAPI(f"O campo '{campo}' deve ser um número inteiro maior que zero.")
    return valor


def chamar(servico, caminho):
    try:
        resposta = requests.get(url(servico) + caminho, timeout=15)
    except requests.RequestException:
        raise ErroAPI(f"Serviço '{servico}' indisponível.", 503)
    if resposta.status_code == 404:
        return None
    if not resposta.ok:
        try:
            mensagem = resposta.json()["erro"]
        except (ValueError, KeyError):
            mensagem = f"Falha no serviço '{servico}'."
        raise ErroAPI(mensagem, resposta.status_code)
    return resposta.json()
