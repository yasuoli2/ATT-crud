import threading
from datetime import date, timedelta

from flask import jsonify, request

from comum.banco import Banco
from comum.config import PORTAS
from comum.web import ErroAPI, chamar, corpo_json, criar_app, inteiro_positivo

PRAZO_PADRAO_DIAS = 14

app = criar_app("emprestimos")
banco = Banco("emprestimos", """
CREATE TABLE IF NOT EXISTS emprestimos (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    livro_id        INTEGER NOT NULL,
    leitor_id       INTEGER NOT NULL,
    data_emprestimo TEXT NOT NULL,
    data_prevista   TEXT NOT NULL,
    data_devolucao  TEXT
);
""")
trava = threading.Lock()


def obter(emprestimo_id):
    emprestimo = banco.um("SELECT * FROM emprestimos WHERE id = ?", (emprestimo_id,))
    if not emprestimo:
        raise ErroAPI("Empréstimo não encontrado.", 404)
    return com_status(emprestimo)


def com_status(emprestimo):
    if emprestimo["data_devolucao"]:
        status = "devolvido"
    elif emprestimo["data_prevista"] < date.today().isoformat():
        status = "atrasado"
    else:
        status = "ativo"
    return {**emprestimo, "status": status}


def data_iso(valor, campo):
    try:
        return date.fromisoformat(valor).isoformat()
    except (TypeError, ValueError):
        raise ErroAPI(f"O campo '{campo}' deve estar no formato AAAA-MM-DD.")


def validar(dados, ignorar_id=0):
    livro_id = inteiro_positivo(dados, "livro_id")
    leitor_id = inteiro_positivo(dados, "leitor_id")
    inicio = data_iso(dados.get("data_emprestimo") or date.today().isoformat(), "data_emprestimo")
    prevista = data_iso(
        dados.get("data_prevista")
        or (date.fromisoformat(inicio) + timedelta(days=PRAZO_PADRAO_DIAS)).isoformat(),
        "data_prevista",
    )
    devolucao = dados.get("data_devolucao")
    if devolucao is not None:
        devolucao = data_iso(devolucao, "data_devolucao")
        if devolucao > date.today().isoformat():
            raise ErroAPI("A data de devolução não pode estar no futuro.")
    if prevista < inicio or (devolucao and devolucao < inicio):
        raise ErroAPI("As datas prevista e de devolução não podem ser anteriores ao empréstimo.")

    livro = chamar("livros", f"/livros/{livro_id}")
    if livro is None:
        raise ErroAPI("O livro informado não existe.", 422)
    if chamar("leitores", f"/leitores/{leitor_id}") is None:
        raise ErroAPI("O leitor informado não existe.", 422)

    if devolucao is None:
        em_uso = banco.um(
            "SELECT COUNT(*) AS total FROM emprestimos "
            "WHERE livro_id = ? AND data_devolucao IS NULL AND id != ?",
            (livro_id, ignorar_id),
        )["total"]
        if em_uso >= livro["quantidade"]:
            raise ErroAPI("Não há exemplares disponíveis deste livro.", 409)

    return {
        "livro_id": livro_id,
        "leitor_id": leitor_id,
        "data_emprestimo": inicio,
        "data_prevista": prevista,
        "data_devolucao": devolucao,
    }


@app.post("/emprestimos")
def criar():
    dados = corpo_json()
    with trava:
        novo = validar(dados)
        novo_id = banco.executar(
            "INSERT INTO emprestimos (livro_id, leitor_id, data_emprestimo, data_prevista, data_devolucao) "
            "VALUES (:livro_id, :leitor_id, :data_emprestimo, :data_prevista, :data_devolucao)",
            novo,
        )
    return jsonify(obter(novo_id)), 201


@app.get("/emprestimos")
def listar():
    condicoes, parametros = [], []
    for campo in ("livro_id", "leitor_id"):
        valor = request.args.get(campo, type=int)
        if valor is not None:
            condicoes.append(f"{campo} = ?")
            parametros.append(valor)
    if request.args.get("status") == "ativo":
        condicoes.append("data_devolucao IS NULL")
    sql = "SELECT * FROM emprestimos"
    if condicoes:
        sql += " WHERE " + " AND ".join(condicoes)
    return jsonify([com_status(e) for e in banco.consultar(sql + " ORDER BY id", parametros)])


@app.get("/emprestimos/<int:emprestimo_id>")
def detalhar(emprestimo_id):
    emprestimo = obter(emprestimo_id)
    emprestimo["livro"] = chamar("livros", f"/livros/{emprestimo['livro_id']}")
    emprestimo["leitor"] = chamar("leitores", f"/leitores/{emprestimo['leitor_id']}")
    return jsonify(emprestimo)


@app.put("/emprestimos/<int:emprestimo_id>")
def atualizar(emprestimo_id):
    dados = corpo_json()
    with trava:
        novo = validar({**obter(emprestimo_id), **dados}, ignorar_id=emprestimo_id)
        banco.executar(
            "UPDATE emprestimos SET livro_id=:livro_id, leitor_id=:leitor_id, "
            "data_emprestimo=:data_emprestimo, data_prevista=:data_prevista, "
            "data_devolucao=:data_devolucao WHERE id=:id",
            {**novo, "id": emprestimo_id},
        )
    return jsonify(obter(emprestimo_id))


@app.delete("/emprestimos/<int:emprestimo_id>")
def excluir(emprestimo_id):
    obter(emprestimo_id)
    banco.executar("DELETE FROM emprestimos WHERE id = ?", (emprestimo_id,))
    return "", 204


if __name__ == "__main__":
    app.run(port=PORTAS["emprestimos"], threaded=True)
