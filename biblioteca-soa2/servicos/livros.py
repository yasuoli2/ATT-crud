import sqlite3

from flask import jsonify

from comum.banco import Banco
from comum.config import PORTAS
from comum.web import ErroAPI, chamar, corpo_json, criar_app, inteiro_positivo, texto

app = criar_app("livros")
banco = Banco("livros", """
CREATE TABLE IF NOT EXISTS livros (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    isbn           TEXT NOT NULL UNIQUE,
    titulo         TEXT NOT NULL,
    autor          TEXT NOT NULL,
    ano_publicacao TEXT,
    capa_url       TEXT,
    quantidade     INTEGER NOT NULL CHECK (quantidade > 0)
);
""")


def obter(livro_id):
    livro = banco.um("SELECT * FROM livros WHERE id = ?", (livro_id,))
    if not livro:
        raise ErroAPI("Livro não encontrado.", 404)
    return livro


def validar(dados):
    isbn = texto(dados, "isbn").replace("-", "").replace(" ", "").upper()
    if not dados.get("titulo") or not dados.get("autor"):
        externo = chamar("catalogo", f"/isbn/{isbn_seguro(isbn)}")
        if externo is None:
            raise ErroAPI("ISBN não encontrado na Open Library. Informe 'titulo' e 'autor'.", 422)
        informados = {k: v for k, v in dados.items() if v not in (None, "")}
        dados = {**externo, **informados}
    return {
        "isbn": isbn,
        "titulo": texto(dados, "titulo"),
        "autor": texto(dados, "autor"),
        "ano_publicacao": str(dados["ano_publicacao"]) if dados.get("ano_publicacao") else None,
        "capa_url": str(dados["capa_url"]) if dados.get("capa_url") else None,
        "quantidade": inteiro_positivo({"quantidade": dados.get("quantidade", 1)}, "quantidade"),
    }


def isbn_seguro(valor):
    if not valor.isalnum():
        raise ErroAPI("ISBN inválido: use 10 ou 13 dígitos.")
    return valor


@app.post("/livros")
def criar():
    livro = validar(corpo_json())
    try:
        novo_id = banco.executar(
            "INSERT INTO livros (isbn, titulo, autor, ano_publicacao, capa_url, quantidade) "
            "VALUES (:isbn, :titulo, :autor, :ano_publicacao, :capa_url, :quantidade)",
            livro,
        )
    except sqlite3.IntegrityError:
        raise ErroAPI("Já existe um livro com este ISBN.", 409)
    return jsonify(obter(novo_id)), 201


@app.get("/livros")
def listar():
    return jsonify(banco.consultar("SELECT * FROM livros ORDER BY id"))


@app.get("/livros/<int:livro_id>")
def detalhar(livro_id):
    return jsonify(obter(livro_id))


@app.put("/livros/<int:livro_id>")
def atualizar(livro_id):
    atual = obter(livro_id)
    novo = validar({**atual, **corpo_json()})
    ativos = chamar("emprestimos", f"/emprestimos?livro_id={livro_id}&status=ativo")
    if novo["quantidade"] < len(ativos):
        raise ErroAPI("A quantidade não pode ser menor que o número de exemplares emprestados.", 409)
    try:
        banco.executar(
            "UPDATE livros SET isbn=:isbn, titulo=:titulo, autor=:autor, "
            "ano_publicacao=:ano_publicacao, capa_url=:capa_url, quantidade=:quantidade WHERE id=:id",
            {**novo, "id": livro_id},
        )
    except sqlite3.IntegrityError:
        raise ErroAPI("Já existe um livro com este ISBN.", 409)
    return jsonify(obter(livro_id))


@app.delete("/livros/<int:livro_id>")
def excluir(livro_id):
    obter(livro_id)
    if chamar("emprestimos", f"/emprestimos?livro_id={livro_id}"):
        raise ErroAPI("Livro possui empréstimos registrados. Exclua-os antes.", 409)
    banco.executar("DELETE FROM livros WHERE id = ?", (livro_id,))
    return "", 204


if __name__ == "__main__":
    app.run(port=PORTAS["livros"], threaded=True)
