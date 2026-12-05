# Biblioteca SOA

Back-end de uma biblioteca (livros, leitores e empréstimos) com arquitetura orientada a serviços.
Python + Flask + SQLite, consumindo a API externa [Open Library](https://openlibrary.org/dev/docs/api/books).

## Como executar

Requer Python 3.9 ou superior.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python executar.py
```

A API fica em `http://127.0.0.1:5000`. O arquivo `requisicoes.http` traz exemplos de todas as
operações (extensão REST Client do VS Code). Execute-os na ordem, começando com o banco vazio
(para zerar, apague a pasta `dados/`).

## Arquitetura

```mermaid
flowchart LR
    C[Cliente] --> G[Gateway :5000]
    G --> L[Livros :5001]
    G --> R[Leitores :5002]
    G --> E[Empréstimos :5003]
    G --> K[Catálogo :5004]
    L --> K
    L --> E
    R --> E
    E --> L
    E --> R
    K --> O[(Open Library)]
    L --- DL[(livros.db)]
    R --- DR[(leitores.db)]
    E --- DE[(emprestimos.db)]
```

* Cada serviço é um processo independente com uma responsabilidade.
* Cada entidade tem o seu próprio banco; um serviço nunca lê o banco de outro.
* A comunicação entre serviços é feita por HTTP/JSON.
* O cliente conhece apenas o gateway.

## Entidades

| Entidade | Campos |
|---|---|
| Livro | id, isbn, titulo, autor, ano_publicacao, capa_url, quantidade |
| Leitor | id, nome, email |
| Empréstimo | id, livro_id, leitor_id, data_emprestimo, data_prevista, data_devolucao |

Relações: um Livro tem vários Empréstimos e um Leitor tem vários Empréstimos (1:N).
Assim, Livro e Leitor se relacionam em N:N por meio de Empréstimo.
Como os bancos são separados, a integridade é garantida pelos serviços, e não por chave estrangeira.

## Endpoints

| Método | Rota | Ação |
|---|---|---|
| POST / GET | `/livros` | criar / listar |
| GET / PUT / DELETE | `/livros/{id}` | ler / atualizar / excluir |
| POST / GET | `/leitores` | criar / listar |
| GET / PUT / DELETE | `/leitores/{id}` | ler / atualizar / excluir |
| POST / GET | `/emprestimos` | criar / listar (filtros `livro_id`, `leitor_id`, `status=ativo`) |
| GET / PUT / DELETE | `/emprestimos/{id}` | ler (com livro e leitor) / atualizar / excluir |
| GET | `/isbn/{isbn}` | consultar a API externa |

O `PUT` aceita atualização parcial: campos omitidos são mantidos.

## Uso da API externa

Ao cadastrar um livro sem título ou autor, o sistema busca os dados (e ano e capa) na Open Library
pelo ISBN. Se o ISBN não existir lá, informe `titulo` e `autor` manualmente.

## Regras de negócio

* ISBN e e-mail são únicos.
* Não se empresta além da quantidade de exemplares.
* O prazo padrão é de 14 dias; o status é `ativo`, `atrasado` ou `devolvido`.
* Livro ou leitor com empréstimos registrados não pode ser excluído.

## Testes

Os testes iniciam os serviços em portas temporárias, sem interferir na aplicação que esteja
rodando nas portas padrão:

```bash
python -m unittest -v
```

O teste sobe os cinco serviços e usa um simulador local no lugar da Open Library.

## Limitações

Projeto acadêmico: não há autenticação e os serviços usam o servidor de desenvolvimento do Flask.
