# Feature Plan: Resposta gerada com contexto recuperado (`POST /api/query`)

- slug: `rag-query`
- delivery_mode: `standard` (não é sensível: sem dados pessoais, sem custo novo no modo local)
- operator_profile: `technical`
- feature_status: `S1 e S2 implementadas (2026-11-29)`. D1–D3 ficaram com as opções recomendadas (a). Falta a S3 completa: a fumaça com 3 perguntas passou; faltam as 10 perguntas e a decisão sobre `think`.
- Fumaça (qwen3:14b, 100% GPU, num_ctx 16384): a busca levou 0,2–1,5 s e a geração 6–9 s (23 s na primeira chamada, que carrega o modelo). Os números saíram verificados e a pergunta fora do corpus voltou com `insufficient_context=true`. Problema observado: numa resposta parcial ("o modelo não é nomeado nos trechos"), o LLM marcou `insufficient_context=false`.
- Revisão: 1 (2026-11-29), base: commit `9cb0e12`

## Decision Brief

- **O que muda:** o backend ganha o subrouter `query`, com `POST /api/query`. Ele recebe uma pergunta, recupera os chunks com a busca híbrida que já existe (`app/retrieval/search.py`), monta o contexto e pede a resposta ao LLM configurado no boot (local via Ollama por padrão). Hoje a API só devolve chunks (`/api/search`); nada gera texto a partir deles.
- **Recomendação:**
  - A resposta sai como JSON validado por schema: `answer`, `citations` e `insufficient_context`.
  - Usa o `complete_json` que já existe, então funciona com Ollama e Anthropic sem método novo.
  - Não tem streaming no MVP.
  - Os números da resposta são conferidos contra os chunks citados.
- **Impacto se a recomendação estiver errada:**
  - Se a geração estruturada piorar a qualidade do texto, ou a latência sem streaming ficar ruim para o uso, é preciso adicionar `complete_text` e streaming (fatia S4).
  - O custo é baixo, porque o retriever e o montador de contexto continuam os mesmos.
- **Evidências e limites:**
  - Confirmado no código:
    - `search()` devolve `Hit` com texto e metadados.
    - `LLMClient` só expõe `complete_json`.
    - O Ollama usa `num_ctx=8192` fixo.
    - O corpus tem 707 chunks; tabelas têm até ~3000 caracteres e prosa ~1200.
  - Não verificado:
    - Latência e qualidade do `qwen3:14b` na RX 9060 XT, porque o Ollama ainda não rodou de ponta a ponta.
    - Não existe conjunto de perguntas de referência.
- **Decisões em aberto:** D1–D3 abaixo. Dono: autor do projeto. Fatias afetadas: S1 e S2.
- **Aprovação pedida:** aprovar o escopo, os REQ e AC e as respostas de D1–D3, para seguir à implementação de S1. Isso não aprova expor a API fora da máquina nem usar a API paga.
- **Fatias prontas de forma independente:** S1, depois de D1 e D2. S3, que é medição manual, pode rodar em paralelo a S2.

## Outcome And Guardrails

- **Resultado:** uma pergunta em linguagem natural sobre o corpus volta com resposta em texto. Cada afirmação é apoiada por citações que apontam para `chunk_id`, documento e página reais, e a resposta diz explicitamente quando o contexto não basta.
- **Guardrails (não pode regredir):**
  - `/api/search`, `/api/health` e as rotas de ingestão mantêm o mesmo contrato.
  - O boot continua sem chamar o LLM.
  - Os testes rodam sem Ollama e sem bge-m3: o encoder e o LLM falsos são injetados em `create_app`.
  - Nenhuma citação aponta para um chunk que não foi enviado no contexto.
  - Nenhum número aparece como verificado sem estar no texto citado.

## Scope And Non-Goals

- **Limite do escopo:** backend apenas, numa única rodada de pergunta e resposta, sobre o corpus já ingerido.
- **Dentro:**
  - Schemas `QueryRequest` e `QueryResponse`.
  - Montagem do contexto com orçamento de tamanho.
  - Prompt fundamentado.
  - Chamada ao LLM e validação das citações.
  - Conferência dos números da resposta.
  - Mapeamento de erros do LLM para HTTP.
  - Testes.
- **Fora (non-goals):**
  - Histórico de conversa (multi-turn).
  - Integração com o frontend (fica para uma fatia separada, depois da API estabilizar).
  - Rerank com cross-encoder.
  - Gravar respostas no banco.
  - Autenticação.
  - Avaliação automática de qualidade da resposta.
  - Extração de registros estruturados, que continua em `scripts/extract.py`.

## Requirements And Acceptance Criteria

| Req ID | Requisito | Dono | Prioridade | Status |
| --- | --- | --- | --- | --- |
| REQ-001 | `POST /api/query` recebe `query` (obrigatória), `k`, `mode`, `doc_ids` e `types`, com a mesma semântica de `/api/search`, e roda a busca antes da geração | autor | P0 | proposto |
| REQ-002 | O contexto enviado ao LLM traz cada chunk numerado [1..n] com documento, página, seção e legenda, e respeita um orçamento de caracteres. Chunks que não cabem saem por ordem de rank, nunca truncados no meio | autor | P0 | proposto |
| REQ-003 | O prompt manda responder só com base no contexto, citar com [n] e marcar `insufficient_context` quando o contexto não sustenta a resposta | autor | P0 | proposto |
| REQ-004 | A resposta traz `answer`, `citations` (n → `chunk_id`, `doc_id`, `page`), `insufficient_context`, os hits usados (`ChunkHit`), `provider`, `model` e tempos de busca e de geração | autor | P0 | proposto |
| REQ-005 | Citações com n fora de 1..n são descartadas e registradas em `warnings` | autor | P0 | proposto |
| REQ-006 | Sem nenhum hit (por exemplo, filtros que excluem tudo), a API responde sem chamar o LLM, com `insufficient_context=true` | autor | P0 | proposto |
| REQ-007 | Falha do LLM vira HTTP 503 (sem conexão), 504 (timeout) ou 502 (resposta inválida após novas tentativas), com mensagem acionável | autor | P0 | proposto |
| REQ-008 | Cada número da resposta é conferido contra o texto dos chunks citados, reutilizando `app.extraction.locate`. Os não encontrados vão para `unverified_numbers` (o comportamento depende de D3) | autor | P1 | proposto |
| REQ-009 | O `num_ctx` do Ollama comporta o maior contexto possível e é configurável | autor | P1 | proposto |

| AC ID | Req ID | Dado | Quando | Então | Dono | Verificação |
| --- | --- | --- | --- | --- | --- | --- |
| AC-001 | REQ-001, REQ-004 | app com FakeEncoder e FakeLLM (padrão de `tests/test_api.py`) | `POST /api/query {"query": "gassmann porosity"}` | 200; `hits` igual ao de `/api/search` com os mesmos parâmetros; `answer`, `citations`, `provider` e `model` presentes | autor | pytest |
| AC-002 | REQ-002 | chunks cujo tamanho somado passa do orçamento | montar o contexto | só entram os primeiros por rank, inteiros; o prompt traz os rótulos [1..n] com documento e página | autor | pytest (unidade) |
| AC-003 | REQ-005 | FakeLLM devolve `citations: [1, 9]` com 3 chunks no contexto | gerar | `citations` só tem a 1, mapeada para o `chunk_id` correto; `warnings` cita a 9 | autor | pytest |
| AC-004 | REQ-006 | `doc_ids: ["string"]` | `POST /api/query` | 200, `hits: []`, `insufficient_context: true`; o FakeLLM não é chamado | autor | pytest |
| AC-005 | REQ-007 | FakeLLM levanta `LLMError` de conexão, de timeout ou de JSON inválido | `POST /api/query` | 503, 504 ou 502, com `detail` explicando a causa | autor | pytest |
| AC-006 | REQ-008 | resposta "Vp de 3,45 km/s [1]" e o chunk 1 contém "3.45" | conferir | `unverified_numbers` vazio; se o chunk tiver "3,54", o número 3,45 aparece em `unverified_numbers` | autor | pytest |
| AC-007 | REQ-003, REQ-009 | Ollama local com `qwen3:14b` e corpus real | rodar as 10 perguntas de fumaça (S3) | toda resposta com afirmação tem ≥ 1 citação válida; perguntas fora do corpus voltam com `insufficient_context=true`; latência p50 anotada | autor | manual (roteiro S3) |

## Open Consequential Decisions

| # | Decisão | Recomendação | Opções | Dono | Fatia afetada |
| --- | --- | --- | --- | --- | --- |
| D1 | Formato da geração | **JSON por schema via `complete_json`, sem streaming.** As citações são validáveis, funciona nos dois provedores sem mudar o `LLMClient` e os testes ficam simples. | (a) JSON por schema, recomendado; (b) texto livre com [n] extraídos por regex e streaming SSE, que dá melhor percepção de latência mas exige `complete_text`/`stream_text` nos dois provedores e parsing frágil; (c) os dois, com `stream: bool` no request | autor | S1, S4 |
| D2 | Idioma da resposta | **O mesmo idioma da pergunta.** O corpus mistura inglês e português, e o prompt fica em inglês, como na extração. | (a) idioma da pergunta; (b) sempre pt-BR; (c) idioma do documento mais citado | autor | S1 |
| D3 | O que fazer com número não verificado | **Devolver a resposta inteira e listar os números em `unverified_numbers`.** A interface decide como sinalizar, e nada é escondido. | (a) só sinalizar; (b) uma nova tentativa pedindo correção e, se persistir, sinalizar; (c) recusar a resposta (`insufficient_context`) | autor | S2 |

**Premissas não bloqueantes** (valem se você não disser o contrário):
- A1: `k` padrão 6, máximo 12. O orçamento de contexto é de 16.000 caracteres (~5–6 mil tokens), e o `num_ctx` sobe para 16384, configurável por `RPA_LLM_NUM_CTX`. O `qwen3:14b` com Q4 e esse contexto cabe nos 16 GB de VRAM.
- A2: `think` fica desligado também na resposta. A S3 mede se ligar melhora a qualidade o bastante para compensar a latência.
- A3: sem limiar mínimo de score. O RRF não é calibrado, então quem decide `insufficient_context` é o LLM.
- A4: o código novo fica em `backend/app/generation/` (`context.py`, `answer.py`). O `llm.py` continua em `app/extraction/` por enquanto (ver T1).
- A5: temperatura 0, para que a resposta seja reproduzível e testável.

## Status And Receipt

- `feature_status`: `draft`, bloqueado só pelas respostas de D1–D3. Os demais requisitos são testáveis e têm dono.
- Run record: não gravado. O diretório `artifacts/runs/` não existe neste repositório, e o relatório de resultado está no fim deste documento.

## References

- Código: `backend/app/retrieval/search.py`, `backend/app/routers/search.py`, `backend/app/schemas/search.py`, `backend/app/extraction/llm.py`, `backend/app/extraction/locate.py`, `backend/tests/test_api.py`, `docker-compose.yml`.
- README da raiz: o fluxo "consulta → recuperação → rerank → LLM", e o princípio de proveniência por valor e de não aceitar números inventados.
- Não existem PRD, ADR ou BRD anteriores em `docs/`.

## Implementation Plan, Task Slices And Verification Plan

| Fatia | Entrega observável | Req / AC | Módulos | Tamanho (confiança) | Verificação | Depende de |
| --- | --- | --- | --- | --- | --- | --- |
| **S1: pergunta → resposta citada** | `POST /api/query` responde com `answer`, `citations` e `hits`; trata o caso sem hits e os erros do LLM | REQ-001–007; AC-001–005 | `schemas/query.py`, `generation/context.py`, `generation/answer.py`, `routers/query.py`, `api/__init__.py`, `tests/test_query_api.py` | M (alta) | pytest | D1, D2 |
| **S2: números conferidos** | `unverified_numbers` preenchido conforme D3 | REQ-008; AC-006 | `generation/verify.py` (reusa `locate`), testes | S (alta) | pytest | S1, D3 |
| **S3: fumaça com o modelo real** | 10 perguntas (7 respondíveis pelo corpus e 3 fora dele) em `eval/query_smoke.md`, com resposta, citações, latência e decisão sobre `think` e `num_ctx` | REQ-003, REQ-009; AC-007 | `extraction/llm.py` (`num_ctx` configurável), `eval/` | S (média: depende do suporte do Ollama à placa AMD) | manual | S1; Ollama instalado com o modelo baixado |
| S4: streaming (opcional) | `stream: true` devolve SSE com tokens e, no fim, as citações | nova REQ, se D1 = (b) ou (c) | `llm.py` (`stream_text` nos dois provedores), router | M (média) | pytest + manual | S1; só se for aprovada |
| T1 (mechanical_refactor, opcional) | `llm.py` sai de `app/extraction/` para `app/llm.py`, porque agora serve à extração e à geração | nenhum comportamento novo | imports, testes | XS (alta) | pytest verde, sem mudar comportamento | antes ou depois de S1, separado |

**Fluxo da S1:**
1. Validar o request.
2. Rodar `search()` numa threadpool.
3. Se não houver hits, devolver a resposta vazia sem chamar o LLM.
4. Se houver, montar o contexto.
5. Chamar `llm.complete_json(SYSTEM, user, AnswerSchema)` numa threadpool, com uma nova tentativa se o JSON vier inválido. O padrão é o de `extract.ask_llm`.
6. Mapear as citações para os chunks e descartar as inválidas.
7. Montar a `QueryResponse`.

## Next Workflow

- `implementation-readiness` para S1, assim que D1 e D2 forem respondidas. Nenhuma questão de arquitetura pede `design-solution`, porque o contrato é aditivo e segue os padrões existentes.

## Outcome Report

```json
{"schema_version": 1, "run_id": "plan-rag-query-2026-11-29", "slug": "rag-query", "workflow": "plan-feature",
 "feature_status": "draft", "started_at": "2026-11-29", "completed_at": "2026-11-29",
 "requirement_trace": {"brd_objectives": [], "requirements": ["REQ-001","REQ-002","REQ-003","REQ-004","REQ-005","REQ-006","REQ-007","REQ-008","REQ-009"],
   "acceptance_criteria": ["AC-001","AC-002","AC-003","AC-004","AC-005","AC-006","AC-007"], "srs": []},
 "completed_evidence": ["leitura do código de busca, LLM, locate e testes da API"],
 "missing_evidence": ["latência e qualidade do qwen3:14b local", "conjunto de perguntas de referência"],
 "decision_needed": ["D1 formato da geração", "D2 idioma da resposta", "D3 números não verificados"],
 "recommended_next_workflow": "implementation-readiness",
 "cost": {"source": "unavailable"}, "agent": {"identity": "claude-code", "model": "claude-opus-5-5"}}
```
