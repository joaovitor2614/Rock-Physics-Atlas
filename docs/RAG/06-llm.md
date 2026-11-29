# 6. Componente generativo (LLM)

Código: `backend/app/extraction/llm.py`
Testes: `backend/tests/test_llm.py`, `backend/tests/test_api.py` (testes de boot)

## O que faz

Isola o LLM atrás de uma interface mínima, para que o resto do código não
dependa do provedor:

```python
class LLMClient(Protocol):
    model: str
    def complete_json(self, system: str, user: str, schema: dict) -> str: ...
```

`complete_json` devolve o texto da resposta, que deve ser um JSON válido para o
JSON Schema recebido. A validação com Pydantic fica com quem chama (ver
[07-extracao.md](07-extracao.md)). Hoje o único consumidor é a extração
estruturada.

## Provedores

O provedor é escolhido **no boot**, por `create_llm_client(provider, model)`:

| `RPA_LLM_PROVIDER` | Classe | Modelo padrão | Requisito |
|---|---|---|---|
| `local` (padrão) | `OllamaClient` | `qwen3:14b` | Ollama rodando (`ollama serve`) |
| `anthropic` | `AnthropicClient` | `claude-sonnet-5-5` | `ANTHROPIC_API_KEY` |

- O nome do provedor é normalizado (sem espaços nas pontas e em minúsculas).
  Um valor desconhecido gera `LLMError` com "inválido".
- O modelo vem do argumento, ou de `RPA_LLM_MODEL`, ou do padrão do provedor.
  Uma variável **vazia** conta como ausente, porque o docker-compose passa
  `RPA_LLM_MODEL=""` quando ela não foi definida.
- Cada cliente expõe `provider` e `model`, que o `GET /api/health` mostra.

### Ollama (`OllamaClient`)

Faz `POST {OLLAMA_HOST}/api/chat` com `urllib`, sem dependência extra:

- `format`: o JSON Schema. O Ollama restringe a geração a esse schema;
- `stream: false`;
- `think: false`: modelos com raciocínio (como o Qwen3) ficam mais lentos e não
  melhoram a cópia literal de células;
- `options.temperature: 0`, para respostas reproduzíveis;
- `options.num_ctx`.

Padrões: host `http://localhost:11434` (no Docker,
`http://host.docker.internal:11434`, o Ollama da máquina) e timeout de 600 s.

### Anthropic (`AnthropicClient`)

Usa o SDK oficial (`anthropic`) com *structured outputs*:

- `client.beta.messages.create` com
  `output_config={"format": {"type": "json_schema", "schema": anthropic.transform_schema(schema)}}`.
  O `transform_schema` deixa o schema do Pydantic no formato estrito que a API
  exige, por exemplo com `additionalProperties: false`;
- `max_tokens=16000`;
- `fallbacks="default"`, com o beta `server-side-fallback-2026-07-01`: se o
  classificador de segurança recusar o pedido, a própria API refaz a requisição
  em outro modelo. Falsos positivos são raros em texto científico, mas sem isso
  o chunk simplesmente falharia;
- `stop_reason` igual a `refusal` ou `max_tokens` vira `LLMError`;
- o retorno é o primeiro bloco de texto da resposta.

**Sem chave, o boot falha.** O `AnthropicClient` levanta `LLMError` na criação,
e o lifespan do FastAPI cria o LLM *antes* de carregar o bge-m3. Assim, uma
configuração inválida derruba o serviço logo no início, com uma mensagem clara.

## Erros

Todos herdam de `LLMError`:

| Situação | Ollama | Anthropic |
|---|---|---|
| HTTP de erro | `LLMError("Ollama respondeu <código>: …")` | `LLMError("Anthropic respondeu <código>: …")` |
| Chave inválida | — | `LLMError("ANTHROPIC_API_KEY inválida: …")` |
| Sem conexão | `LLMConnectionError` (sugere `ollama serve`) | `LLMConnectionError` |
| Timeout | `LLMTimeoutError` | `LLMTimeoutError` |

> As subclasses `LLMConnectionError`, `LLMTimeoutError` e `LLMInvalidResponseError`
> e a variável `RPA_LLM_NUM_CTX` (padrão 16384) estão no working tree, mas ainda
> não commitadas. Fazem parte do trabalho em andamento do `POST /api/query`
> (ver [PRD rag-query](../prd/prd-rag-query.md)). No commit `9cb0e12`, os erros
> eram todos `LLMError`.

## Como escolher na prática

```bash
uv run python backend/run.py --llm-provider local            # Ollama
uv run python backend/run.py --llm-provider anthropic        # exige ANTHROPIC_API_KEY
RPA_LLM_PROVIDER=anthropic docker compose up --build         # Docker
```

O script de extração também aceita `--provider` e `--model`. Detalhes de
configuração em [09-operacao.md](09-operacao.md).

## Limitações

- **Só saída JSON.** Não há `complete_text` nem streaming. O PRD do `/api/query`
  discute se isso basta para respostas em texto.
- **O boot não testa o provedor.** Com `local`, o backend sobe mesmo com o
  Ollama desligado; o erro só aparece na primeira chamada. Com `anthropic`, o boot
  confere que existe uma chave, mas não que ela é válida.
- **O Ollama não tem retry de rede**: uma falha de conexão ou um timeout vira erro
  direto. O cliente da Anthropic usa as novas tentativas padrão do SDK, que o
  código não configura. Além disso, a extração tenta mais uma vez quando o JSON
  vem inválido.
- **Não testado contra a API real.** Os testes do `AnthropicClient` usam um SDK
  falso, que confere o payload enviado e o tratamento de `stop_reason`.
