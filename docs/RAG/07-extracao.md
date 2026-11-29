# 7. Extração estruturada

Código: `backend/app/extraction/extract.py`, `backend/app/extraction/locate.py`,
`backend/app/schemas/record.py`, `scripts/extract.py`
Testes: `backend/tests/test_extraction.py`

## O que faz

É a etapa de geração do RAG neste projeto: transforma um chunk (em geral, de
tabela) em **registros estruturados** de Vp, Vs, densidade e porosidade, cada um
com proveniência e com um status de verificação.

As responsabilidades são divididas de propósito:

- **O LLM só interpreta.** Ele decide qual célula é Vp, de qual amostra e
  litologia, em quais condições, e se o valor é medido ou citado. Ele copia os
  números **como estão escritos**.
- **O código garante:**
  - a proveniência: documento, página e `chunk_id` vêm do chunk, nunca do LLM;
  - que o número existe literalmente no texto (`locate`);
  - a conversão do texto em número (`parse_value`).

## Schemas (`app/schemas/record.py`)

**O que o LLM devolve:** `ChunkExtraction`, que é `{"values": [ExtractedValue, ...]}`.

| Campo de `ExtractedValue` | Conteúdo |
|---|---|
| `property` | `vp`, `vs`, `rho` (densidade) ou `phi` (porosidade) |
| `value_raw` | o número como está no texto: `"2,43"`, `"24.3"`, `"0,30 – 0,45"` |
| `unit_raw` | unidade como escrita: `"km/s"`, `"%"`, `"g/cm3"` |
| `sample`, `lithology`, `conditions` | como escritos no texto |
| `origin` | `measured`, `cited` ou `unknown` |
| `cited_ref` | referência citada, se houver |

**O registro final:** `Record`.

| Campo | Origem |
|---|---|
| `extracted` | o `ExtractedValue` do LLM |
| `source` | `doc_id`, `page`, `chunk_id`, `caption`, `section`, tirados dos metadados do chunk |
| `value_min`, `value_max` | número interpretado, na unidade original (iguais para um valor único) |
| `span` | posição de `value_raw` no texto do chunk |
| `status` | `located`, `ambiguous`, `not_found` ou `unparsable` |
| `model` | modelo que extraiu |

## Fluxo (`extract_chunk`)

1. **Prompt.** O prompt de sistema (`SYSTEM_PROMPT`, em inglês) lista as 4
   propriedades e as regras:
   - copiar os números caractere a caractere, mantendo o separador decimal;
   - não converter, arredondar nem inferir;
   - um intervalo é um único valor;
   - definir `origin` pela atribuição no texto ("after X", nota "*");
   - não extrair módulos, razões Vp/Vs nem impedâncias.

   O prompt do usuário traz a `Section`, a `Table caption` e o `Excerpt`.

   O prompt está em inglês porque modelos locais seguem instruções em inglês com
   mais consistência, e o corpus mistura os dois idiomas.
2. **Chamada e validação** (`ask_llm`). O código chama
   `client.complete_json(system, user, ChunkExtraction.model_json_schema())` e
   valida a resposta com Pydantic. Se ela for inválida, faz **uma nova tentativa**
   (`MAX_ATTEMPTS = 2`), incluindo o erro no prompt. Depois de duas respostas
   inválidas, levanta `ValueError`.
3. **Verificação** (`to_records`). Para cada valor:
   - `locate(value_raw, texto_do_chunk, sample)` procura o número no texto;
   - `parse_value(value_raw, unit_raw)` converte o texto em `(mínimo, máximo)`;
   - o status é `not_found` se `locate` não achou; senão, `unparsable` se a
     conversão falhou; senão, o status de `locate` (`located` ou `ambiguous`).

## `locate`: o número existe no texto?

É a defesa barata contra números inventados. O padrão de busca aceita
diferenças **só de forma, nunca de dígitos**:

- vírgula ou ponto como separador decimal (`2,43` casa com `2.43`);
- espaços e traços variados em intervalos (`0,30 – 0,45` casa com `0.30-0.45`);
- sinal de menos tipográfico (`−0,05` casa com `-0,05`).

Dígitos diferentes nunca casam, e `2,4` não casa dentro de `12,45`, porque o
padrão não pode estar colado a outro dígito ou separador. Com várias
ocorrências, `sample` escolhe a da linha certa da tabela. Se ainda houver
dúvida, o resultado é `ambiguous`, com a primeira ocorrência, para revisão humana.

## `parse_value`: texto para número

- `"2,43"` vira `(2.43, 2.43)`, e `"0,30 – 0,45"` vira `(0.30, 0.45)`. Um traço entre
  dois números é separador de intervalo, não sinal de menos.
- Com vírgula **e** ponto, o último separador é o decimal: `3.450,5` e `3,450.5`.
- Só com vírgula e três casas depois dela, o número é tratado como milhar **apenas**
  em unidades grandes (`m/s`, `ft/s`, `kg/m3`): `3,450 m/s` vira 3450, mas `3,450 km/s`
  vira 3,45.
- Sem número, ou com mais de dois, devolve `None`, e o registro fica `unparsable`.

A conversão de unidade (por exemplo, km/s para m/s) **não** é feita; os valores
ficam na unidade original.

## Execução: `scripts/extract.py`

```bash
uv run python scripts/extract.py [--doc PREFIXO] [--limit N] \
    [--provider local|anthropic] [--model NOME] [--all-chunks]
```

- **Entrada:** `data/parsed/*.jsonl`. Por padrão, só os chunks de **tabela**;
  `--all-chunks` inclui a prosa.
- **Saída:** `data/extracted/<modelo>/<doc>.jsonl`, um `Record` por linha. A
  saída é separada por modelo para comparar modelos contra o gold set.
- Um `LLMError` (provedor fora do ar, chave inválida) interrompe a execução.
  Um JSON inválido depois das tentativas só pula o chunk e conta `erro_llm`.
- Ao fim de cada documento, mostra a contagem de status.

## Limitações

- **Não está na API.** A extração roda só pelo script, sobre todos os chunks de
  tabela, sem passar pela busca.
- **O script ignora `RPA_DATA_DIR`.** Os caminhos `data/parsed` e `data/extracted`
  são fixos na raiz do repositório, ao contrário da ingestão e do backend.
- **Sem validação física.** Um Vp de 38 km/s passa se estiver escrito no texto.
  A pasta `backend/app/validation/` está vazia.
- **`origin` depende do LLM** e não é verificado pelo código.
- **Valores de figuras** e de texto corrido sem número literal ficam fora do alcance.
- **Sem gold set**, ainda não há medida de precisão e recall.
