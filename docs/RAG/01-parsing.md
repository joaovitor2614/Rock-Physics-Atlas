# 1. Parsing dos PDFs

Código: `backend/app/ingestion/parse.py`
Testes: `backend/tests/test_ingestion.py` (seção `parse.py`)

## O que faz

Transforma um PDF em uma lista de `Document` do LangChain, **um por página**,
com o texto limpo e metadados mínimos. As tabelas que o PyMuPDF detecta saem
como markdown dentro do texto da página. Quem as separa da prosa é o
[chunking](02-chunking.md).

## Entrada e saída

- **Entrada:** caminho de um PDF (em produção, `<data>/raw_pdfs/<doc>.pdf`).
- **Saída:** `list[Document]`, só com as páginas que têm texto depois da limpeza.

Metadados de cada página:

| Campo | Origem | Exemplo |
|---|---|---|
| `doc_id` | nome do arquivo sem extensão | `PBPV7Q89BN` |
| `source_file` | nome do arquivo | `PBPV7Q89BN.pdf` |
| `page` | página do PyMuPDF + 1 (começa em 1) | `3` |
| `total_pages` | metadado do PDF | `5` |
| `pdf_title` | título do PDF, sem espaços nas pontas (vazio se ausente) | `""` |

Esses metadados seguem para todos os chunks da página e são a base da
proveniência (documento e página de cada valor).

## Como funciona

1. `PyMuPDFLoader(path, mode="page", extract_tables="markdown")` lê o PDF.
2. `clean_text` limpa o texto de cada página:
   - remove o caractere de substituição `�` (glifos que o PDF não mapeia);
   - remove "réguas", linhas com 20 ou mais caracteres de `_`, `-`, `=` ou espaço;
   - remove espaços e tabs no fim das linhas;
   - reduz três ou mais quebras de linha seguidas para duas (um parágrafo vazio);
   - remove espaços nas pontas.
3. Páginas que ficam vazias depois da limpeza são descartadas.

## Decisões

- **PyMuPDF em vez de Docling, GROBID ou Marker.** O README previa comparar
  parsers em cerca de 20 artigos. O PyMuPDF foi adotado por ser local, rápido e
  por já extrair tabelas em markdown. A comparação não foi feita.
- **Uma página por `Document`.** A página é a unidade de proveniência. O
  chunking nunca junta texto de duas páginas no mesmo chunk, então todo chunk
  tem uma página exata.

## Limitações

- **Sem OCR:** PDFs escaneados (só imagem) não produzem texto. As páginas são
  descartadas sem aviso.
- **Qualidade das tabelas:** depende da detecção do PyMuPDF. Tabelas sem bordas
  ou com células mescladas podem sair como prosa ou com colunas deslocadas.
- **Texto em colunas, cabeçalhos e rodapés** de página entram no texto como o
  PyMuPDF os ordena. Não há remoção de cabeçalho ou rodapé repetido.
- O `langchain-community` emite um `DeprecationWarning` (o pacote está sendo
  descontinuado). O loader funciona, mas o import precisará migrar.
