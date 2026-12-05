import sqlite3

from flask import jsonify

from comum.banco import Banco
from comum.config import PORTAS
from comum.web import ErroAPI, chamar, corpo_json, criar_app, texto

app = criar_app("leitores")
banco = Banco("leitores", """
CREATE TABLE IF NOT EXISTS leitores (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    nome  TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE
);
""")


def obter(leitor_id):
    leitor = banco.um("SELECT * FROM leitores WHERE id = ?", (leitor_id,))
    if not leitor:
        raise ErroAPI("Leitor não encontrado.", 404)
    return leitor


def validar(dados):
    nome = texto(dados, "nome")
    email = texto(dados, "email").lower()
    if "@" not in email:
        raise ErroAPI("E-mail inválido.")
    return {"nome": nome, "email": email}


def salvar(sql, parametros):
    try:
        return banco.executar(sql, parametros)
    except sqlite3.IntegrityError:
        raise ErroAPI("Já existe um leitor com este e-mail.", 409)


@app.post("/leitores")
def criar():
    novo_id = salvar("INSERT INTO leitores (nome, email) VALUES (:nome, :email)", validar(corpo_json()))
    return jsonify(obter(novo_id)), 201


@app.get("/leitores")
def listar():
    return jsonify(banco.consultar("SELECT * FROM leitores ORDER BY id"))


@app.get("/leitores/<int:leitor_id>")
def detalhar(leitor_id):
    return jsonify(obter(leitor_id))


@app.put("/leitores/<int:leitor_id>")
def atualizar(leitor_id):
    novo = validar({**obter(leitor_id), **corpo_json()})
    salvar("UPDATE leitores SET nome=:nome, email=:email WHERE id=:id", {**novo, "id": leitor_id})
    return jsonify(obter(leitor_id))


@app.delete("/leitores/<int:leitor_id>")
def excluir(leitor_id):
    obter(leitor_id)
    if chamar("emprestimos", f"/emprestimos?leitor_id={leitor_id}"):
        raise ErroAPI("Leitor possui empréstimos registrados. Exclua-os antes.", 409)
    banco.executar("DELETE FROM leitores WHERE id = ?", (leitor_id,))
    return "", 204


if __name__ == "__main__":
    app.run(port=PORTAS["leitores"], threaded=True)
