import os

import requests
from flask import jsonify

from comum.config import PORTAS
from comum.web import ErroAPI, criar_app

URL_OPEN_LIBRARY = os.getenv("URL_OPEN_LIBRARY", "https://openlibrary.org/api/books")

app = criar_app("catalogo")


@app.get("/isbn/<isbn>")
def buscar_por_isbn(isbn):
    isbn = isbn.replace("-", "").replace(" ", "").upper()
    if len(isbn) not in (10, 13) or not isbn[:-1].isdigit() or isbn[-1] not in "0123456789X":
        raise ErroAPI("ISBN inválido: use 10 ou 13 dígitos.")
    chave = f"ISBN:{isbn}"
    try:
        resposta = requests.get(
            URL_OPEN_LIBRARY,
            params={"bibkeys": chave, "jscmd": "data", "format": "json"},
            headers={"User-Agent": "BibliotecaSOA/1.0 (trabalho academico)"},
            timeout=10,
        )
        resposta.raise_for_status()
        livro = resposta.json().get(chave)
    except (requests.RequestException, ValueError):
        raise ErroAPI("Não foi possível consultar a Open Library.", 502)
    if not livro:
        raise ErroAPI("ISBN não encontrado na Open Library.", 404)
    return jsonify(
        isbn=isbn,
        titulo=livro.get("title"),
        autor=", ".join(a["name"] for a in livro.get("authors", [])) or None,
        ano_publicacao=livro.get("publish_date"),
        capa_url=livro.get("cover", {}).get("medium"),
    )


if __name__ == "__main__":
    app.run(port=PORTAS["catalogo"], threaded=True)
