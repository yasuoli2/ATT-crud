import os
import sqlite3
from contextlib import contextmanager

from comum.config import pasta_dados


class Banco:
    def __init__(self, nome, esquema):
        self.caminho = os.path.join(pasta_dados(), f"{nome}.db")
        with self.conexao() as con:
            con.executescript(esquema)

    @contextmanager
    def conexao(self):
        con = sqlite3.connect(self.caminho)
        con.row_factory = sqlite3.Row
        try:
            with con:
                yield con
        finally:
            con.close()

    def consultar(self, sql, parametros=()):
        with self.conexao() as con:
            return [dict(linha) for linha in con.execute(sql, parametros)]

    def um(self, sql, parametros=()):
        linhas = self.consultar(sql, parametros)
        return linhas[0] if linhas else None

    def executar(self, sql, parametros=()):
        with self.conexao() as con:
            return con.execute(sql, parametros).lastrowid
