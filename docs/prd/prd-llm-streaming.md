# Feature Plan: Streaming da resposta gerada (`POST /api/query/stream`)

- slug: `llm-streaming`
- delivery_mode: `standard` (não é sensível: sem dados pessoais, sem custo novo, LLM local)
- operator_profile: `technical`
- feature_status: `S1–S4 implementadas e verificadas (2026-12-03)`. D1–D3 aprovadas com as opções recomendadas (a)
- Revisão: 1 (2026-12-03), base: commit `9b34881`, com alterações locais não commitadas
- Substitui a fatia S4 de [`prd-rag-query.md`](prd-rag-query.md)

## Decision Brief

- **Problema:** `/api/query` e o chat só mostram algo depois que o LLM termina. O `OllamaClient` envia `stream: false`, o router espera `generate()` retornar e o front-end espera o JSON completo.
- **Recomendação:**
  - Rota nova `POST /api/query/stream`, com resposta em Server-Sent Events (SSE). `/api/query` não muda.
  - Manter a saída JSON por schema e decodificar o campo `answer` enquanto os fragmentos chegam.
  - Enviar os trechos recuperados antes do primeiro token. Citações, números não verificados e avisos chegam no evento final.
- **Impacto se estiver errada:** o decodificador depende de o Ollama gerar `answer` como primeiro campo. Se um modelo mudar a ordem ou o formato, o texto deixa de aparecer aos poucos, mas o evento final continua correto.
- **Evidências (confirmadas em 2026-12-03):**
  - Ollama 0.40.19 com `qwen3:14b`, `stream: true`, `format` (schema) e `think: false` devolve fragmentos do JSON em NDJSON, com `answer` primeiro. Numa chamada curta: 31 fragmentos, o primeiro aos 2,4 s e o último aos 3,9 s.
  - Linha de base dos testes: 99 passam.
- **Limites:**
  - Streaming não reduz o tempo total. A busca e o processamento do prompt continuam antes do primeiro token.
  - O tempo até o primeiro token com o contexto real (~16 mil caracteres) não foi medido.
  - O repasse de SSE pelo proxy do Vite não foi testado.
  - A sondagem usou um schema equivalente escrito à mão e um único prompt.
- **Aprovação pedida:** escopo, requisitos e D1–D3. Depois disso, S1 pode começar.
- **Fatias prontas de forma independente:** S1. As demais dependem dela.

## Outcome And Guardrails

- **Resultado:** o texto da resposta aparece progressivamente, tanto para quem consome a API quanto no chat, e termina com os mesmos dados que `/api/query` devolve hoje.
- **Guardrails:**
  - Contrato e comportamento de `/api/query`, `/api/search`, `/api/health` e ingestão não mudam.
  - A extração (`app/extraction/extract.py`) continua usando `complete_json`.
  - Citações e proveniência continuam resolvidas pelo código, nunca pelo LLM.
  - Texto ainda não verificado não pode parecer verificado na interface.
  - O boot continua sem chamar o LLM, e os testes rodam sem Ollama e sem bge-m3.
  - Nenhuma dependência nova.

## Scope And Non-Goals

- **Dentro:** streaming no cliente Ollama, no componente generativo, na API e no chat; cancelamento quando o cliente desconecta; botão "Parar"; testes e documentação.
- **Fora:** histórico de conversa, WebSocket, retomada de stream interrompido, streaming na extração e na ingestão, renderização de Markdown, outros provedores de LLM, framework de testes no front-end.

## Contrato proposto

Requisição: o mesmo `QueryRequest` de `/api/query`. Resposta: `200 text/event-stream`. Cada evento tem `event:` e uma linha `data:` com JSON.

| Evento | Quantas vezes | `data` | Significado |
| --- | --- | --- | --- |
| `context` | 1, primeiro | `{query, model, hits: ChunkHit[], search_ms}` | A busca terminou |
| `delta` | 0..n | `{text}` | Pedaço novo de `answer`, já sem escapes JSON |
| `reset` | 0..1 | `{reason}` | O JSON veio inválido: descartar o texto, vem nova tentativa |
| `done` | 1, terminal | `QueryResponse` completa | `answer` deste evento é a versão oficial |
| `error` | 1, terminal | `{status, detail}` | `status` segue o mapeamento atual: 502, 503 ou 504 |

Regras:
- Todo stream termina em `done` ou `error`. Conexão fechada sem nenhum dos dois é erro no cliente.
- Query vazia ou requisição inválida continua sendo HTTP 422, antes de abrir o stream. Falha na busca continua sendo erro HTTP.
- Sem nenhum hit: `context` com `hits: []` e `done` direto, sem chamar o LLM.
- Headers: `Cache-Control: no-cache` e `X-Accel-Buffering: no`.

## Desenho técnico

```
Ollama (NDJSON) → OllamaClient.stream_json → AnswerDecoder → generate_stream → router (SSE) → fetch + ReadableStream → useChat
```

| Arquivo | Mudança |
| --- | --- |
| `backend/app/extraction/llm.py` | Novo `stream_json(system, user, schema) -> Iterator[str]` no `LLMClient` e no `OllamaClient`. Extrair a montagem do payload e o mapeamento de erros para uso comum com `complete_json` |
| `backend/app/generation/stream.py` (novo) | `AnswerDecoder`: recebe fragmentos do JSON e devolve o texto novo de `answer` |
| `backend/app/generation/answer.py` | Novo `generate_stream()`. Extrair de `generate()` a verificação final (citações, números, avisos) e o prompt de nova tentativa, para os dois caminhos usarem o mesmo código |
| `backend/app/schemas/query.py` | Modelos dos dados de `context`, `delta`, `reset` e `error` |
| `backend/app/routers/query.py` | Rota `/query/stream`. Extrair a busca e a montagem da `QueryResponse` para funções comuns |
| `frontend/src/api/client.ts` | `api.queryStream(query, handlers, signal)`, com parser de SSE (`EventSource` não faz POST) |
| `frontend/src/types/query.ts`, `types/chat.ts` | Tipos dos eventos; a mensagem ganha `hits`, `streaming` e `stopped` |
| `frontend/src/composables/useChat.ts` | Acumular `delta`, tratar `reset`, `done` e `error`; `stop()` com `AbortController`; `groupByArticle` passa a aceitar `Pick<QueryResponse, 'hits' \| 'citations'>` |
| `frontend/src/components/ChatMessage.vue` | Mostrar o texto parcial e o estado ("Buscando trechos…", "Gerando…") |
| `frontend/src/components/ArticlesPanel.vue` | Mostrar os artigos já no `context` |
| `frontend/src/components/ChatInput.vue`, `views/ChatView.vue` | Botão "Parar" e rolagem durante o streaming |

### Pontos de atenção

1. **Decodificador incremental.** Um fragmento pode terminar no meio de `\n`, `\"`, `\uXXXX` ou de um par substituto. O decodificador só libera sequências completas e para na aspa que fecha a string.
2. **Erros no meio do stream.** Mapear: linha com `error` → `LLMError`; fim sem `done: true` ou queda da conexão (`OSError`, `IncompleteRead`) → `LLMConnectionError`; `TimeoutError` → `LLMTimeoutError`. Os 600 s passam a valer, na prática, como tempo máximo sem receber dados.
3. **Cancelamento.** O gerador síncrono roda com `iterate_in_threadpool`, e o router o fecha num `finally`, o que fecha a conexão com o Ollama. Se o cliente sair antes do primeiro fragmento (modelo carregando), o fechamento só acontece quando ele chegar. Isso precisa de teste, porque o Starlette não fecha o gerador síncrono por conta própria.
4. **Nova tentativa.** Hoje ela é invisível. No streaming o usuário já viu texto, por isso existe o evento `reset`.
5. **Painel de artigos.** `ArticlesPanel` fecha os trechos abertos sempre que `articles` muda, o que aconteceria no `done`. Passar a reiniciar só quando mudar a mensagem. Antes do `done`, trocar "não citado na resposta" por "aguardando a resposta".
6. **Rolagem.** `ChatView` só rola quando muda a quantidade de mensagens ou `loading`. Observar também o tamanho do texto, e rolar apenas se o usuário já estiver no fim.
7. **Acessibilidade.** Não anunciar cada `delta` ao leitor de tela: usar `aria-busy` na mensagem e um único `role="status"`.

## Requirements And Acceptance Criteria

| Req ID | Requisito | Dono | Prioridade | Status |
| --- | --- | --- | --- | --- |
| REQ-001 | A API oferece `POST /api/query/stream` conforme o contrato acima | autor | P0 | implementado |
| REQ-002 | O texto é entregue à medida que o LLM gera, sem escapes nem sintaxe JSON | autor | P0 | implementado |
| REQ-003 | O resultado final tem a mesma verificação de `/api/query` | autor | P0 | implementado |
| REQ-004 | Falhas e JSON inválido são comunicados pelo stream | autor | P0 | implementado |
| REQ-005 | O chat mostra o texto progressivamente e os artigos assim que a busca termina | autor | P0 | implementado |
| REQ-006 | Desconexão do cliente encerra a geração no Ollama | autor | P1 | implementado |
| REQ-007 | O usuário pode parar a geração pelo chat | autor | P2 | implementado |
| REQ-008 | A documentação descreve o contrato e o comportamento | autor | P1 | implementado |

| AC ID | Req ID | Dado | Quando | Então | Dono | Verificação |
| --- | --- | --- | --- | --- | --- | --- |
| AC-001 | REQ-001 | app com `FakeEncoder` e LLM falso com `stream_json` | `POST /api/query/stream` | `text/event-stream`; ordem `context`, `delta`+, `done` | autor | pytest |
| AC-002 | REQ-002 | JSON com `\n`, `\"`, `\\`, `\uXXXX` e par substituto, cortado em cada posição possível | decodificar | a concatenação dos deltas é igual a `answer` | autor | pytest |
| AC-003 | REQ-003 | mesma resposta falsa nas duas rotas | comparar | `done` é igual ao corpo de `/api/query`, exceto `timings` | autor | pytest |
| AC-004 | REQ-001 | filtros que excluem tudo | chamar o stream | `context` e `done`; o LLM não é chamado | autor | pytest |
| AC-005 | REQ-001 | query só com espaços | chamar o stream | HTTP 422 | autor | pytest |
| AC-006 | REQ-004 | LLM falha antes ou depois do primeiro fragmento | chamar o stream | termina em `error` com 502, 503 ou 504 e `detail` | autor | pytest |
| AC-007 | REQ-004 | primeira tentativa inválida, segunda válida | chamar o stream | `reset` entre as tentativas e `done` no fim; duas inválidas terminam em `error` 502 | autor | pytest |
| AC-008 | REQ-002 | `urlopen` falso com NDJSON, linha de erro e fim sem `done` | `stream_json` | envia `stream: true`, `format` e `think: false`; entrega os fragmentos; mapeia as exceções | autor | pytest |
| AC-009 | REQ-006 | stream em andamento | o consumidor é fechado | o gerador do LLM é fechado | autor | pytest + manual (`ollama ps`, uso da GPU) |
| AC-010 | REQ-005 | app rodando com o modelo real, local e no Docker | enviar uma pergunta | os artigos aparecem antes do texto; o texto cresce aos poucos; citações, avisos e tempo aparecem no fim; trechos abertos continuam abertos | autor | manual + `npm run build` |
| AC-011 | REQ-005 | erro no meio da geração | observar o chat | o texto parcial fica, marcado como incompleto, com o erro; o envio é liberado | autor | manual |
| AC-012 | REQ-007 | geração em andamento | clicar em "Parar" | o texto parcial fica marcado como "interrompida, não verificada"; dá para perguntar de novo | autor | manual |
| AC-013 | REQ-008 | docs atualizados | revisar | `README.md`, `docs/RAG/06-llm.md` e `docs/RAG/09-operacao.md` descrevem a rota, com exemplo `curl -N` | autor | revisão |

## Open Consequential Decisions

| Decision | Owner | Affected slice | Required input |
| --- | --- | --- | --- |
| **D1. Contrato.** (a) rota nova `/api/query/stream` com SSE, **recomendado**: mantém o `response_model` e os clientes atuais; (b) campo `stream: true` em `/api/query`: uma rota só, com dois formatos de resposta; (c) rota nova com NDJSON: parser mais simples, menos padronizado | autor | S1 | escolher a, b ou c |
| **D2. Formato da geração.** (a) manter JSON por schema e decodificar `answer`, **recomendado**: preserva citações e `insufficient_context`; (b) texto livre: dispensa o decodificador, mas exige novo prompt, citações só por regex e outra forma de obter `insufficient_context`; (c) duas chamadas (texto e depois metadados): aumenta a latência total | autor | S1 | escolher a, b ou c |
| **D3. Texto antes da verificação.** (a) mostrar ao vivo, marcado como "verificando" até o `done`, **recomendado**; (b) liberar por frase já conferida: mais complexo, e a citação pode vir depois do número; (c) mostrar só os artigos ao vivo e o texto no fim: não resolve o pedido | autor | S2 | escolher a, b ou c |

**Premissas não bloqueantes:**
- A1: o front-end passa a usar só a rota com streaming.
- A2: erros do LLM chegam como evento `error` (HTTP 200), mesmo antes do primeiro token, para que `context` saia logo após a busca.
- A3: uma resposta interrompida não é verificada nem retomada.
- A4: o tempo até o primeiro token vai para o log do backend; `Timings` não muda.

## Status And Receipt

- `feature_status`: `implementado`
- Run record: não gravado (`artifacts/runs/` não existe no repositório).
- Não havia ledger de evidências (`docs/product/`) nem ADRs. As referências auxiliares do workflow (`product-management/*`, `common-*`) não estão disponíveis neste ambiente.

## References

- Código lido: `backend/app/extraction/llm.py`, `backend/app/generation/{answer,context,verify}.py`, `backend/app/routers/query.py`, `backend/app/schemas/{query,generation,search}.py`, `backend/tests/{test_query,test_llm}.py`, `frontend/src/{api/client.ts,composables/useChat.ts,views/ChatView.vue,components/ChatMessage.vue,components/ArticlesPanel.vue}`, `frontend/vite.config.ts`, `docker-compose.yml`.
- [`prd-rag-query.md`](prd-rag-query.md) e [`06-llm.md`](../RAG/06-llm.md).

## Implementation Plan, Task Slices And Verification Plan

| Fatia | Entrega observável | Req / AC | Tamanho (confiança) | Verificação | Depende de |
| --- | --- | --- | --- | --- | --- |
| **S1: streaming pela API** | `curl -N` mostra `context`, os `delta` e `done` | REQ-001–004; AC-001–008 | M (alta) | pytest + `curl -N` | D1, D2 |
| **S2: streaming no chat** | resposta aparece aos poucos na interface, com os artigos antes | REQ-005; AC-010, AC-011 | M (média) | `npm run build` + manual | S1, D3 |
| **S3: cancelamento e "Parar"** | parar ou fechar a aba encerra a geração | REQ-006, REQ-007; AC-009, AC-012 | S (média) | pytest + manual | S1, S2 |
| **S4: documentação e fumaça** | docs atualizados; tempo até o primeiro token e total anotados para 5 perguntas | REQ-008; AC-013 | XS (alta) | revisão + manual | S1–S3 |

Ordem dentro de S1, com testes junto de cada passo:
1. `stream_json` no cliente (AC-008).
2. `AnswerDecoder` (AC-002).
3. `generate_stream`, com a verificação final compartilhada (AC-003, AC-007).
4. Rota SSE (AC-001, AC-004–006).

Comandos de verificação:

```bash
uv run --extra retrieval pytest backend/tests -q
cd frontend && npm run build
curl -N -X POST http://localhost:8000/api/query/stream -H "Content-Type: application/json" -d '{"query":"gassmann"}'
curl -N -X POST http://localhost:5173/api/query/stream -H "Content-Type: application/json" -d '{"query":"gassmann"}'
```

O último comando confere se o proxy do Vite não segura os eventos.

Antes de começar: há alterações não commitadas em `README.md` e `backend/Dockerfile`. Convém commitá-las, porque S4 também edita o `README.md`.

## Verificação da implementação (2026-12-03)

- `pytest`: 108 passam. `npm run build` (no container do front-end): sem erros.
- Docker com o modelo real: cinco perguntas pela API e uma pelo proxy do Vite; tempos em [06-llm.md](../RAG/06-llm.md#tempos-medidos).
- Cancelamento (AC-009): o backend registrou a interrupção e o log do Ollama mostrou `cancel task`.
- Interface (AC-010 a AC-012), no Edge headless: texto progressivo com os artigos antes, trechos abertos mantidos, "Parar", erro no meio do stream, conexão cortada e `reset` (os três últimos com respostas simuladas).
- AC-010 foi verificado no Docker. O modo local, sem Docker, não foi exercitado.

## Next Workflow

- `implementation-readiness` para S1, depois da aprovação de D1 e D2.

## Outcome Report

```json
{"schema_version": 1, "run_id": "plan-llm-streaming-2026-12-03", "slug": "llm-streaming", "workflow": "plan-feature",
 "feature_status": "implemented", "started_at": "2026-12-03", "completed_at": "2026-12-03",
 "requirement_trace": {"brd_objectives": [], "requirements": ["REQ-001","REQ-002","REQ-003","REQ-004","REQ-005","REQ-006","REQ-007","REQ-008"],
   "acceptance_criteria": ["AC-001","AC-002","AC-003","AC-004","AC-005","AC-006","AC-007","AC-008","AC-009","AC-010","AC-011","AC-012","AC-013"], "srs": []},
 "completed_evidence": ["leitura do código de geração, API e front-end", "sondagem de streaming com schema no Ollama 0.40.19 / qwen3:14b", "99 testes passando"],
 "missing_evidence": ["tempo até o primeiro token com contexto real", "SSE através do proxy do Vite"],
 "decision_needed": ["D1 contrato", "D2 formato da geração", "D3 texto antes da verificação"],
 "recommended_next_workflow": "implementation-readiness",
 "cost": {"source": "unavailable"}, "agent": {"identity": "claude-code", "model": "claude-sonnet-5-5"}}
```
