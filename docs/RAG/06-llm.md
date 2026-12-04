# 6. Componente generativo (LLM)

Código: `backend/app/extraction/llm.py`, `backend/app/core/config.py`,
`backend/app/core/exceptions/llm/exceptions.py`
Testes: `backend/tests/test_llm.py`, `backend/tests/test_query_stream.py`,
`backend/tests/test_api.py` (teste de boot)

## O que faz

Isola o LLM atrás de uma interface mínima, para que quem chama não dependa de
como ele é servido:

```python
class LLMClient(Protocol):
    model: str
    def complete_json(self, system: str, user: str, schema: dict) -> str: ...
    def stream_json(self, system: str, user: str, schema: dict) -> Generator[str, None, None]: ...
```

`complete_json` devolve o texto da resposta, que deve ser um JSON válido para o
JSON Schema recebido. `stream_json` entrega o mesmo texto em fragmentos, e
fechar o gerador encerra a geração. A validação com Pydantic fica com quem chama:
`app.generation.answer` usa o schema `GeneratedAnswer`, em
`app/schemas/generation.py`.

Os testes injetam LLMs falsos que seguem o mesmo protocolo.

## Ollama

O único provedor é o **Ollama** (https://ollama.com). Ele roda **fora** do
backend: na própria máquina ou, com Docker, no host. O backend não sobe nem
gerencia o Ollama. Antes de usar:

```bash
ollama serve            # sobe a API do Ollama em http://localhost:11434
ollama pull qwen3:14b   # baixa o modelo uma vez (~9 GB)
```

`create_llm_client(model=None)` devolve um `OllamaClient` e **não abre
conexão**. O backend sobe mesmo com o Ollama desligado, e o erro só aparece na
primeira pergunta, como HTTP 503 em `/api/query`.

Os dois métodos fazem `POST {OLLAMA_HOST}/api/chat` com `urllib`, sem
dependência extra. O payload leva:

| Campo | Valor | Por quê |
|---|---|---|
| `format` | o JSON Schema | o Ollama restringe a geração ao schema |
| `stream` | `false` em `complete_json`, `true` em `stream_json` | com `true`, o Ollama responde em NDJSON, um fragmento por linha |
| `think` | `false` | modelos com raciocínio (como o Qwen3) ficam mais lentos e não melhoram a cópia literal de valores |
| `options.temperature` | `0` | respostas reproduzíveis |
| `options.num_ctx` | `RPA_LLM_NUM_CTX` | cabe o contexto de `/api/query` |

O timeout é de 600 s. No streaming ele vale para cada leitura, ou seja, é o
tempo máximo sem receber dados.

## Streaming (`POST /api/query/stream`)

Código: `app/generation/stream.py`, `generate_stream` em
`app/generation/answer.py` e `app/routers/query.py`.

```
Ollama (NDJSON) → stream_json → AnswerDecoder → generate_stream → SSE → chat
```

| Evento | Vezes | `data` |
|---|---|---|
| `context` | 1, primeiro | `{query, model, hits, search_ms}` |
| `delta` | 0..n | `{text}`: pedaço novo da resposta, não verificado |
| `reset` | 0..1 | `{reason}`: descartar o texto, vem nova tentativa |
| `done` | final | a mesma `QueryResponse` de `/api/query` |
| `error` | final | `{status, detail}`: 502, 503, 504 ou 500 (falha inesperada) |

- A saída do LLM continua sendo o JSON de `GeneratedAnswer`. O `AnswerDecoder`
  extrai o texto de `answer` enquanto o JSON chega, e depende de esse ser o
  primeiro campo. Se não for, não há `delta`, mas o `done` continua correto.
- Citações, números não verificados e avisos só existem no `done`, porque
  precisam da resposta completa. O chat marca o texto como não verificado até lá.
- Depois que o stream abre, o status HTTP já é 200: falhas do LLM chegam como
  evento `error`. Query vazia continua sendo HTTP 422.
- Quando o cliente desconecta, o router fecha o gerador, o que fecha a conexão
  com o Ollama e cancela a geração. Se isso acontecer enquanto se espera um
  fragmento (por exemplo, com o modelo carregando), o fechamento só ocorre
  quando ele chegar.

```bash
curl -N -X POST http://localhost:8000/api/query/stream -H "Content-Type: application/json" -d '{"query":"gassmann"}'
```

### Tempos medidos

2026-12-03, Docker (backend em CPU), `qwen3:14b` no Ollama 0.40.19 do host,
707 chunks. Segundos desde o envio da pergunta:

| Pergunta | Trechos (`context`) | Primeiro texto | Total |
|---|---|---|---|
| Vp de arenitos saturados com salmoura (primeira chamada) | 4,8 | 26,0 | 30,6 |
| Substituição de fluidos de Gassmann | 3,4 | 6,0 | 9,7 |
| Porosidade e velocidade das ondas P | 0,3 | 3,4 | 6,6 |
| Propriedades elásticas no campo de Búzios | 1,0 | 3,6 | 5,4 |
| Fora do corpus (receita de bolo) | 0,4 | 2,9 | 4,5 |

O streaming não reduz o tempo total. A espera até o primeiro texto é a busca
mais o processamento do prompt pelo modelo (e a carga dele, na primeira chamada).

## Configuração (`app/core/config.py`)

Os padrões ficam em `Settings` (pydantic-settings), no `.env.example` e no
`docker-compose.yml`. `llm.py` não guarda nenhum padrão.

| Variável | Padrão | Uso |
|---|---|---|
| `OLLAMA_HOST` | `http://localhost:11434` | endereço do Ollama |
| `RPA_LLM_MODEL` | `qwen3:14b` | modelo |
| `RPA_LLM_NUM_CTX` | `16384` | janela de contexto, em tokens |

- **Precedência:** variável de ambiente, depois o `.env` da raiz, depois o padrão.
- **Variável vazia conta como ausente** (`env_ignore_empty`). O docker-compose
  passa `VAR=""` quando a variável não foi definida.
- **Cache:** `get_settings()` é lido uma vez por processo, com `lru_cache`. Os
  testes limpam o cache e ignoram o `.env` local (`backend/tests/conftest.py`).
- **Modelo por linha de comando:** `backend/run.py --llm-model` sobrescreve
  `RPA_LLM_MODEL`.
- **No Docker,** o compose define `OLLAMA_HOST` a partir de `DOCKER_OLLAMA_HOST`,
  que tem como padrão `http://host.docker.internal:11434`, o Ollama do host. O
  `OLLAMA_HOST` do `.env` aponta para `localhost`, que dentro do container é o
  próprio container.

## Erros (`app/core/exceptions/llm/exceptions.py`)

| Exceção | Quando | HTTP em `/api/query` |
|---|---|---|
| `LLMConnectionError` | Ollama inalcançável (fora do ar, host errado) | 503 |
| `LLMTimeoutError` | sem resposta em 600 s | 504 |
| `LLMInvalidResponseError` | JSON inválido depois das novas tentativas (`app.generation.answer`) | 502 |
| `LLMError` | base; ex.: o Ollama respondeu com erro HTTP (modelo não baixado) | 502 |

As três primeiras herdam de `LLMError`.

## Limitações

- **Só saída JSON.** Não há `complete_text`.
- **Sem retomada de stream.** Uma resposta interrompida não é verificada nem continuada.
- **Sem retry de rede.** Uma falha de conexão ou um timeout vira erro direto. A
  única nova tentativa é a de quem chama, quando o JSON vem inválido.
- **O boot não confere o Ollama** nem se o modelo foi baixado.
