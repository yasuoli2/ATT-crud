import os

PORTAS = {
    "gateway": int(os.getenv("PORT_GATEWAY", "5000")),
    "livros": int(os.getenv("PORT_LIVROS", "5001")),
    "leitores": int(os.getenv("PORT_LEITORES", "5002")),
    "emprestimos": int(os.getenv("PORT_EMPRESTIMOS", "5003")),
    "catalogo": int(os.getenv("PORT_CATALOGO", "5004")),
}


def url(servico):
    return os.getenv(f"URL_{servico.upper()}", f"http://127.0.0.1:{PORTAS[servico]}")


def pasta_dados():
    padrao = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dados")
    caminho = os.getenv("PASTA_DADOS", padrao)
    os.makedirs(caminho, exist_ok=True)
    return caminho
