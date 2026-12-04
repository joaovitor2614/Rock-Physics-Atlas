# 7. Conferência literal de números

Código: `backend/app/extraction/locate.py`
Testes: `backend/tests/test_locate.py`

## O que faz

É a defesa barata contra números inventados: `locate` verifica se um número
escrito pelo LLM existe literalmente no texto de um chunk. A conferência de
números do `/api/query` (`app/generation/verify.py`) a usa.

## `locate`: o número existe no texto?

O padrão de busca aceita diferenças **só de forma, nunca de dígitos**:

- vírgula ou ponto como separador decimal (`2,43` casa com `2.43`);
- espaços e traços variados em intervalos (`0,30 – 0,45` casa com `0.30-0.45`);
- sinal de menos tipográfico (`−0,05` casa com `-0,05`).

Dígitos diferentes nunca casam, e `2,4` não casa dentro de `12,45`, porque o
padrão não pode estar colado a outro dígito ou separador. Com várias
ocorrências, o argumento opcional `sample` escolhe a da linha certa da tabela.
Se ainda houver dúvida, o resultado é `ambiguous`, com a primeira ocorrência.

## Limitações

- **Sem validação física.** Um Vp de 38 km/s passa se estiver escrito no texto.
- **Valores de figuras** ficam fora do alcance.
