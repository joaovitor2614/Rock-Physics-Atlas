# 3. Embedding

Código: `backend/app/ingestion/embed.py`
Testes: `backend/tests/test_embed.py`, `backend/tests/test_ingestion.py` (seção de embeddings)

## O que faz

Gera, para cada chunk, duas representações com o modelo **`BAAI/bge-m3`**:

- **Densa:** vetor de 1024 dimensões, normalizado. Serve à busca semântica por
  cosseno e acha trechos com o mesmo sentido, mesmo com outras palavras ou em
  outro idioma.
- **Esparsa (lexical):** um peso por token do tokenizer do bge-m3. Serve ao
  casamento de termos exatos, como "Gassmann", "Hertz-Mindlin" ou nomes de amostras.

As duas saem da mesma passada do modelo. A representação ColBERT (multivetor)
do bge-m3 não é gerada (`return_colbert_vecs=False`).

O mesmo `Embedder` embeda os chunks na ingestão e as perguntas na
[busca](05-busca.md). Por isso a pergunta e os chunks ficam no mesmo espaço.

## Parâmetros

| Constante | Valor | Papel |
|---|---|---|
| `MODEL_NAME` | `BAAI/bge-m3` | Modelo do Hugging Face |
| `MAX_LENGTH` | 2048 tokens | Comprimento máximo antes de truncar |
| `BATCH_SIZE` | 16 | Chunks por lote no `encode` |

`MAX_LENGTH = 2048` cobre os maiores chunks sem truncar. A prosa tem uns 1200
caracteres (300 a 400 tokens), mas as tabelas chegam a uns 3000 caracteres, e
números viram muitos tokens.

## Texto enviado ao modelo (`embedding_text`)

O texto completo do chunk continua no JSONL. O que vai para o modelo é:

- **Prosa:** o próprio texto do chunk, que já começa com `[seção]`.
- **Tabela:** `[seção]` + o texto **sem as linhas separadoras** do markdown
  (`|---|---|`), que só acrescentam tokens sem significado. Linhas em branco
  repetidas são colapsadas. A legenda e as linhas com valores ficam, porque
  litologia e números importam para o casamento lexical.

## `Embedder`

- Carrega o modelo uma única vez (`BGEM3FlagModel` do pacote `FlagEmbedding`).
- **Dispositivo:** usa `cuda` se o torch enxergar uma GPU, senão `cpu`. Usa fp16 só
  em GPU, porque em CPU ele é mais lento e menos preciso.
- `encode(texts)` devolve um dicionário de arrays numpy:
  - `dense` `(N, 1024)` float32;
  - `sparse_indptr` `(N+1,)`, `sparse_tokens` `(nnz,)` e `sparse_weights` `(nnz,)`:
    os pesos lexicais em formato **CSR**. Os tokens e pesos do chunk `i` estão em
    `[sparse_indptr[i], sparse_indptr[i+1])`.
- Se o extra `retrieval` (torch e FlagEmbedding) não estiver instalado, a
  criação falha com uma mensagem que manda rodar `uv sync --extra retrieval`.
- Os pesos (~2 GB) ficam no cache do Hugging Face (`HF_HOME`; no Docker, o
  volume `hf-cache`).

## Arquivo gravado: `<data>/embeddings/<doc>.npz`

`embed_chunks(chunks, embedder, out_path)` grava:

| Array | Forma | Conteúdo |
|---|---|---|
| `chunk_ids` | `(N,)` | ids na mesma ordem do `.jsonl` |
| `dense` | `(N, 1024)` | vetores normalizados (produto escalar = cosseno) |
| `sparse_indptr` | `(N+1,)` | ponteiros CSR |
| `sparse_tokens` | `(nnz,)` | ids de token |
| `sparse_weights` | `(nnz,)` | pesos lexicais |
| `model` | escalar | `BAAI/bge-m3` |
| `fingerprint` | escalar | ver abaixo |

Um documento sem chunks gera um `.npz` válido e vazio, sem chamar o modelo.

`load_embeddings(path)` lê o arquivo de volta e converte a parte esparsa em uma
lista de dicionários `{token_id: peso}` por chunk. Ela é usada nos testes. O
[índice](04-indice.md) lê o `.npz` direto, em formato vetorizado.

## Cache por fingerprint

`fingerprint(texts)` é um SHA-256 de `MODEL_NAME`, `MAX_LENGTH` e de todos os
textos embedados, em ordem. `is_up_to_date(path, fp)` compara com o fingerprint
gravado no `.npz`.

Na ingestão, se o fingerprint não mudou, o documento **não é re-embedado** e o
relatório mostra `"cached"`. Para forçar, use `force_embed: true`. Mudar o
modelo, o `MAX_LENGTH`, o chunking ou o `embedding_text` invalida o cache.

## Desempenho

- Não há medição registrada do tempo de embedding do corpus. O custo cresce
  com o número de chunks e é bem maior em CPU, que é o caso da imagem Docker.
  Por isso o embedding roda em background na API (ver
  [08-ingestao-api.md](08-ingestao-api.md)), para não prender a requisição HTTP.
- O boot do backend carrega o bge-m3 para embedar as perguntas. Na primeira
  vez, o download dos pesos domina o tempo de boot. O healthcheck do compose
  dá 600 s de `start_period` por causa disso.

## Limitações

- Não há prefixo de instrução para a pergunta (o bge-m3 não exige).
- O fingerprint não entra na validação do [índice](04-indice.md), que compara
  só os `chunk_ids`.
