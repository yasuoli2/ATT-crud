import os

PORTAS = {
    "gateway": 5000,
    "livros": 5001,
    "leitores": 5002,
    "emprestimos": 5003,
    "catalogo": 5004,
}


def url(servico):
    return os.getenv(f"URL_{servico.upper()}", f"http://127.0.0.1:{PORTAS[servico]}")


def pasta_dados():
    padrao = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dados")
    caminho = os.getenv("PASTA_DADOS", padrao)
    os.makedirs(caminho, exist_ok=True)
    return caminho
