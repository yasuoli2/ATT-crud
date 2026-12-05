import requests
from flask import Response, jsonify, request

from comum.config import PORTAS, url
from comum.web import ErroAPI, criar_app

ROTAS = {
    "livros": "livros",
    "leitores": "leitores",
    "emprestimos": "emprestimos",
    "isbn": "catalogo",
}

app = criar_app("gateway")


@app.get("/")
def indice():
    return jsonify(sistema="Biblioteca SOA", recursos=[f"/{r}" for r in ROTAS])


@app.route("/<recurso>", methods=["GET", "POST", "PUT", "DELETE"])
@app.route("/<recurso>/<item>", methods=["GET", "POST", "PUT", "DELETE"])
def encaminhar(recurso, item=None):
    servico = ROTAS.get(recurso)
    if not servico:
        raise ErroAPI("Rota não encontrada.", 404)
    if item is not None and not item.replace("-", "").isalnum():
        raise ErroAPI("Rota não encontrada.", 404)
    caminho = f"/{recurso}" + (f"/{item}" if item else "")
    try:
        resposta = requests.request(
            request.method,
            url(servico) + caminho,
            params=request.args,
            data=request.get_data(),
            headers={"Content-Type": request.content_type or "application/json"},
            timeout=30,
        )
    except requests.RequestException:
        raise ErroAPI(f"Serviço '{servico}' indisponível.", 503)
    return Response(resposta.content, resposta.status_code,
                    content_type=resposta.headers.get("Content-Type"))


if __name__ == "__main__":
    app.run(port=PORTAS["gateway"], threaded=True)
