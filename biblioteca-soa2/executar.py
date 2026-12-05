import os
import subprocess
import sys
import time

SERVICOS = ["catalogo", "livros", "leitores", "emprestimos", "gateway"]
RAIZ = os.path.dirname(os.path.abspath(__file__))


def main():
    processos = {
        nome: subprocess.Popen([sys.executable, "-m", f"servicos.{nome}"], cwd=RAIZ)
        for nome in SERVICOS
    }
    print("Gateway disponível em http://127.0.0.1:5000  (Ctrl+C para encerrar)")
    try:
        while True:
            for nome, processo in processos.items():
                if processo.poll() is not None:
                    print(f"O serviço '{nome}' parou. Verifique se a porta está livre.")
                    return
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for processo in processos.values():
            processo.terminate()


if __name__ == "__main__":
    main()
