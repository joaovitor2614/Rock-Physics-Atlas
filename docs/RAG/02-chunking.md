# 2. Chunking

Código: `backend/app/ingestion/chunk.py` (função pública `chunk_pages`)
Testes: `backend/tests/test_ingestion.py` (seção `chunk.py`)

## O que faz

Recebe as páginas do [parsing](01-parsing.md) e devolve os chunks que serão
embedados e recuperados. A estratégia segue a estrutura do artigo:

- **Tabelas** viram chunks próprios (`type="table"`), nunca misturados com prosa.
- **A prosa** é dividida por **seção** (Introduction, Methods, Results…) e,
  dentro da seção, em pedaços de cerca de 1200 caracteres.
- A **seção** e a **legenda da tabela** viram metadados e também entram no texto
  do chunk.

## Parâmetros

| Constante | Valor | Papel |
|---|---|---|
| `PROSE_CHUNK_SIZE` | 1200 | Tamanho-alvo, em caracteres, de um chunk de prosa |
| `PROSE_OVERLAP` | 150 | Sobreposição entre chunks de prosa vizinhos |
| `TABLE_MAX_CHARS` | 3000 | Acima disso a tabela é dividida por linhas |

Os tamanhos efetivos podem passar um pouco desses valores, porque o prefixo
`[seção]` e a legenda são somados ao texto *depois* do corte. No corpus atual,
a prosa vai de 11 a 1262 caracteres (mediana 746) e as tabelas de 283 a 3187
(mediana 1108).

## Algoritmo

`chunk_pages` percorre as páginas em ordem. O estado `section` (começa em
`"Front matter"`) e a última legenda vista (`last_caption`) **atravessam as
páginas**: uma seção que começa na página 3 continua valendo na página 4.

Para cada página:

1. **Separar blocos** (`_split_blocks`): linhas que casam com `| ... |` formam
   blocos de tabela; as demais, blocos de prosa. A ordem da página é mantida.
2. **Bloco de tabela:**
   - descartado se tiver menos de 4 células com conteúdo (`_is_empty_table`).
     Isso elimina tabelas falsas, como molduras e layouts de capa detectados como tabela;
   - dividido por `_split_table` se passar de `TABLE_MAX_CHARS`: as linhas são
     agrupadas até o limite, e **o cabeçalho (e a linha separadora `|---|`) é
     repetido em cada parte**, para que cada pedaço diga o que são as colunas;
   - cada parte vira um chunk com `last_caption` na primeira linha do texto.
3. **Bloco de prosa:**
   - se contém uma legenda (`Table 2: …`, `Tabela III - …`), ela vira a
     `last_caption`, que vale para as tabelas seguintes. A legenda costuma vir
     logo antes da tabela no PDF;
   - `_split_sections` quebra o bloco em cada cabeçalho de seção detectado; o
     cabeçalho atualiza `section` e não entra no texto;
   - cada trecho de seção passa pelo `RecursiveCharacterTextSplitter`.

### Detecção de cabeçalho de seção

`_is_heading` aceita uma linha com menos de 90 caracteres que case com um de
dois padrões:

- **Nome conhecido** (inglês ou português), com número opcional:
  - Abstract/Resumo, Introduction/Introdução;
  - Methods/Methodology/Metodologia, Materials and Methods, Data/Dataset;
  - Results/Resultados, Discussion/Discussão, Conclusions/Conclusões;
  - Acknowledgements/Agradecimentos, References/Referências.

  Exemplos: `1. Introduction`, `RESULTS`, `IV. Discussão`.
- **Cabeçalho numerado genérico:** `2.1 Rock physics model`. O título começa
  com maiúscula, tem de 3 a 61 caracteres e não pode ter dígitos, vírgula,
  ponto e vírgula, dois-pontos, parênteses, `=` ou `/`. A regra existe para não
  confundir com linhas como `2.13 to 2.75 g/cm3`.

### Divisão da prosa

`RecursiveCharacterTextSplitter` com separadores em ordem de preferência:
parágrafo (`\n\n`), linha (`\n`), frase (`. `), `; `, espaço e, por último,
caractere. Com `keep_separator="end"`, a pontuação fica no fim do chunk anterior.
Parágrafos inteiros são preservados sempre que cabem, porque um valor numérico
e suas condições (pressão, fluido) costumam estar na mesma frase ou no mesmo parágrafo.

Cada pedaço recebe o prefixo `[<seção>]\n` no texto.

## Saída

Um `Document` por chunk, com os metadados da página mais:

| Campo | Prosa | Tabela |
|---|---|---|
| `type` | `"text"` | `"table"` |
| `section` | seção corrente | seção corrente |
| `caption` | `None` | última legenda vista (ou `None`) |
| `chunk_id` | `<doc_id>:p<n>` | `<doc_id>:t<n>` |
| `start_index` | posição do pedaço no texto da seção (do splitter) | — |

Os contadores `n` são por documento e começam em 1, separados para prosa e
tabela. Exemplo real:

```json
{"doc_id": "PBPV7Q89BN", "source_file": "PBPV7Q89BN.pdf", "page": 1,
 "total_pages": 5, "pdf_title": "", "start_index": 0, "type": "text",
 "section": "Front matter", "caption": null, "chunk_id": "PBPV7Q89BN:p1"}
```

A ingestão grava os chunks em `<data>/parsed/<doc>.jsonl`, um por linha, como
`{"text": ..., "metadata": ...}` (ver [08-ingestao-api.md](08-ingestao-api.md)).

## Decisões

- **Seção no texto, não só no metadado.** O prefixo `[Results]` entra no
  embedding e na busca lexical, o que ajuda a separar valores medidos
  (Results) de valores citados (Introduction).
- **Legenda no início do chunk de tabela.** Sem ela, uma tabela de números não
  diz qual rocha nem qual propriedade descreve.
- **Tabela nunca é cortada no meio de uma linha**, e cada parte repete o
  cabeçalho.

## Limitações

- **`chunk_id` depende da posição.** Se o chunking de um documento mudar,
  os ids mudam e os embeddings antigos deixam de valer (o
  [índice](04-indice.md) detecta isso e ignora o documento).
- **A legenda "vaza".** `last_caption` vale para *todas* as tabelas seguintes até
  aparecer outra legenda, inclusive em páginas posteriores. Uma tabela sem
  legenda própria herda a da tabela anterior.
- **Detecção de seção por regex.** Títulos fora dos padrões não mudam a seção.
  Linhas de texto curtas que casam com o padrão numerado podem virar seção por
  engano.
- **Chunks muito curtos** (o menor tem 11 caracteres) não são descartados nem
  fundidos com o vizinho.
