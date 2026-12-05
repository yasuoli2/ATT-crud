import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import requests

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class FalsaOpenLibrary(BaseHTTPRequestHandler):
    def do_GET(self):
        chave = parse_qs(urlparse(self.path).query)["bibkeys"][0]
        livro = {"title": "Clean Code", "authors": [{"name": "Robert C. Martin"}]}
        corpo = {chave: livro} if chave == "ISBN:9780132350884" else {}
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(corpo).encode())

    def log_message(self, *args):
        pass


class TesteSistema(unittest.TestCase):
    @staticmethod
    def porta_disponivel():
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]

    @classmethod
    def setUpClass(cls):
        cls.falsa = ThreadingHTTPServer(("127.0.0.1", 0), FalsaOpenLibrary)
        threading.Thread(target=cls.falsa.serve_forever, daemon=True).start()
        cls.pasta = tempfile.TemporaryDirectory()
        cls.portas = {}
        for nome in ("catalogo", "livros", "leitores", "emprestimos", "gateway"):
            porta = cls.porta_disponivel()
            while porta in cls.portas.values():
                porta = cls.porta_disponivel()
            cls.portas[nome] = porta
        ambiente = {
            **os.environ,
            "PASTA_DADOS": cls.pasta.name,
            "URL_OPEN_LIBRARY": f"http://127.0.0.1:{cls.falsa.server_port}",
            "NO_PROXY": "127.0.0.1,localhost",
        }
        for nome, porta in cls.portas.items():
            ambiente[f"PORT_{nome.upper()}"] = str(porta)
            ambiente[f"URL_{nome.upper()}"] = f"http://127.0.0.1:{porta}"
        cls.processos = {
            nome: subprocess.Popen(
                [sys.executable, "-m", f"servicos.{nome}"],
                cwd=RAIZ,
                env=ambiente,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            for nome in cls.portas
        }
        try:
            for nome, porta in cls.portas.items():
                url_saude = f"http://127.0.0.1:{porta}/saude"
                limite = time.monotonic() + 15
                while True:
                    processo = cls.processos[nome]
                    if processo.poll() is not None:
                        raise RuntimeError(f"O serviço '{nome}' encerrou durante a inicialização.")
                    try:
                        resposta = requests.get(url_saude, timeout=0.5)
                        if resposta.ok and resposta.json().get("servico") == nome:
                            break
                    except requests.RequestException:
                        pass
                    if time.monotonic() >= limite:
                        raise RuntimeError(f"O serviço '{nome}' não ficou disponível.")
                    time.sleep(0.1)
        except Exception:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        for processo in getattr(cls, "processos", {}).values():
            if processo.poll() is None:
                processo.terminate()
                processo.wait()
        cls.falsa.shutdown()
        cls.pasta.cleanup()

    def pedir(self, metodo, caminho, esperado, corpo=None):
        base = f"http://127.0.0.1:{self.portas['gateway']}"
        r = requests.request(metodo, base + caminho, json=corpo, timeout=20)
        self.assertEqual(r.status_code, esperado, f"{metodo} {caminho}: {r.text}")
        return r.json() if r.content else None

    def test_fluxo_completo(self):
        livro = self.pedir("POST", "/livros", 201, {"isbn": "978-0132350884"})
        self.assertEqual(livro["titulo"], "Clean Code")
        self.assertEqual(livro["autor"], "Robert C. Martin")
        self.pedir("POST", "/livros", 409, {"isbn": "9780132350884"})
        self.pedir("POST", "/livros", 422, {"isbn": "9780000000000"})
        self.pedir("POST", "/livros", 400, {"isbn": "abc/../x"})
        self.pedir("GET", "/isbn/123", 400)
        self.assertEqual(len(self.pedir("GET", "/livros", 200)), 1)

        ana = self.pedir("POST", "/leitores", 201, {"nome": "Ana", "email": "ana@x.com"})
        bia = self.pedir("POST", "/leitores", 201, {"nome": "Bia", "email": "bia@x.com"})
        self.pedir("POST", "/leitores", 409, {"nome": "Outra", "email": "ANA@x.com"})
        self.pedir("PUT", f"/leitores/{ana['id']}", 200, {"nome": "Ana Maria"})
        self.assertEqual(self.pedir("GET", f"/leitores/{ana['id']}", 200)["nome"], "Ana Maria")

        pedido = {"livro_id": livro["id"], "leitor_id": ana["id"]}
        emprestimo = self.pedir("POST", "/emprestimos", 201, pedido)
        self.assertEqual(emprestimo["status"], "ativo")
        self.pedir("POST", "/emprestimos", 409, {**pedido, "leitor_id": bia["id"]})
        self.pedir("POST", "/emprestimos", 422, {**pedido, "livro_id": 999})
        self.pedir("POST", "/emprestimos", 422, {**pedido, "leitor_id": 999})

        detalhe = self.pedir("GET", f"/emprestimos/{emprestimo['id']}", 200)
        self.assertEqual(detalhe["livro"]["titulo"], "Clean Code")
        self.assertEqual(detalhe["leitor"]["nome"], "Ana Maria")

        self.pedir("DELETE", f"/livros/{livro['id']}", 409)
        self.pedir("DELETE", f"/leitores/{ana['id']}", 409)

        devolvido = self.pedir("PUT", f"/emprestimos/{emprestimo['id']}", 200,
                               {"data_devolucao": emprestimo["data_emprestimo"]})
        self.assertEqual(devolvido["status"], "devolvido")
        segundo = self.pedir("POST", "/emprestimos", 201, {**pedido, "leitor_id": bia["id"]})
        self.pedir("PUT", f"/emprestimos/{emprestimo['id']}", 409, {"data_devolucao": None})

        self.assertEqual(self.pedir("PUT", f"/livros/{livro['id']}", 200,
                                    {"quantidade": 3})["quantidade"], 3)
        self.pedir("PUT", f"/livros/{livro['id']}", 400, {"quantidade": 0})

        self.pedir("DELETE", f"/emprestimos/{emprestimo['id']}", 204)
        self.pedir("DELETE", f"/emprestimos/{segundo['id']}", 204)
        self.pedir("DELETE", f"/livros/{livro['id']}", 204)
        self.pedir("DELETE", f"/leitores/{ana['id']}", 204)
        self.pedir("GET", f"/livros/{livro['id']}", 404)


if __name__ == "__main__":
    unittest.main()
