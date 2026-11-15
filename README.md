# RockPhys Atlas

> Transforma artigos open-access em um banco consultável e comparável de parâmetros de física de rochas, com cada valor ligado ao trecho de origem.

**Status:** ideia / pré-PoC. 

---

## 1. Motivação

### O problema

Quem trabalha com física de rochas e modelagem petroelástica precisa constantemente de valores como Vp, Vs, densidade, porosidade, módulos elásticos e coeficientes de modelos (Gassmann, Hertz-Mindlin, Raymer etc.). Esses números estão espalhados em tabelas de centenas de artigos, e muitas vezes um artigo apenas reaproveita um valor publicado em outro.

Hoje o processo é, em geral:

- busca manual de PDFs e leitura de tabelas;
- planilhas pessoais, sem padronização de unidades, condições (pressão efetiva, fluido, saturação) ou fonte;
- compilações antigas, que não acompanham a literatura recente.

O resultado é que comparar valores entre artigos é lento, difícil de auditar e fácil de errar (unidade trocada, condição diferente, valor citado confundido com valor medido).

### Por que RAG, e por que não "mais um chatbot de PDF"

A pergunta do usuário é semântica ("arenito friável, 20–30% de porosidade, saturado com salmoura"), então recuperação semântica ajuda. Mas a resposta útil **não é um parágrafo**: é um conjunto de registros estruturados, comparáveis e rastreáveis. Um LLM genérico responde de memória, sem proveniência e com risco de números inventados.

A diferença que este projeto busca:

- **Dados estruturados** (schema fixo), não texto livre.
- **Proveniência por valor**: DOI, página e trecho de origem.
- **Medido vs. citado**: distinguir o que o artigo determinou do que ele apenas reproduz de outro trabalho.
- **Validação física**: unidades e faixas plausíveis checadas automaticamente.

### Panorama existente (pesquisa preliminar)

- RAG geocientífico existe, mas é majoritariamente Q&A sobre texto: [GeoGPT-RAG](https://arxiv.org/html/2509.09686v2), pilotos de dados de poços/sísmica (EAGE), assistentes de documentação de simuladores.
- Extração estruturada de parâmetros de artigos já foi demonstrada fora da geofísica: [LitCurate](https://arxiv.org/pdf/2608.27629) (equação de estado do manto inferior, com proveniência), [modelos constitutivos](https://arxiv.org/abs/2602.16551) (precisão ~80% com humano no loop) e [shock-physics](https://arxiv.org/abs/2604.07584) (valores lidos de figuras são o ponto fraco).
- Não encontrei, em uma busca inicial, solução focada em física de rochas. **Isso não prova ausência**; a novidade precisa ser confirmada com busca mais profunda.
- Ferramentas genéricas (Elicit, Consensus) extraem em tabela, mas não conhecem unidades, litologias e modelos da área.

### Objetivos pessoais

1. **Aprendizado técnico:** ingestão e parsing de PDFs científicos, chunking, metadados, embeddings, busca híbrida, rerank, extração estruturada e, principalmente, avaliação de qualidade (recuperação e extração).
2. **Portfólio:** demonstração visual (gráfico clicável até a fonte) de um problema reconhecível por geofísicos.

---

## 2. Abordagem inicial

### Visão geral do fluxo

```
PDFs OA ──► parsing ──► chunks + metadados ──► índice híbrido (vetor + BM25)
                                                      │
 consulta / filtros ──► recuperação ──► rerank ──► extração com schema (LLM)
                                                      │
                                   validação (unidade, faixa física)
                                                      │
                              registros no Postgres ──► API ──► UI (tabela + scatter + snippet)
```

### Schema de registro (rascunho)

| Campo | Exemplo |
|---|---|
| rocha / litologia | arenito siliciclástico |
| propriedade | Vp |
| valor + unidade | 3,8 km/s |
| condições | pressão efetiva, fluido, saturação, porosidade |
| modelo usado | Gassmann, Hertz-Mindlin... |
| origem do valor | `medido` ou `citado` |
| fonte | DOI, página, trecho |

### Componentes

- **Parsing:** Docling, GROBID ou Marker (a decidir comparando em ~20 artigos). Tabelas tratadas como unidade própria.
- **Chunking:** por seção e por tabela, mantendo a legenda como metadado.
- **Embeddings:** modelo local (ex.: `bge-m3`), com opção de API para comparação.
- **Busca híbrida:** vetor + BM25, porque termos exatos ("Gassmann", "Biot") importam.
- **Filtros e rerank:** por litologia, método e ano; rerank dos candidatos antes da extração.
- **Extração:** LLM com saída JSON validada (Pydantic), mais checagem de unidade e de faixa física.
- **Armazenamento:** PostgreSQL + pgvector (um serviço guarda vetores e registros).
- **Backend:** Python + FastAPI (endpoints de busca, registros e proveniência).
- **Frontend:** Vue 3 com filtros, tabela, scatter (ex.: Vp × porosidade) e painel com o snippet citado.
- **Infra:** Docker Compose (`frontend`, `backend`, `postgres`).

### Avaliação

- **Gold set manual** de 100–200 valores extraídos à mão de artigos do corpus.
- Métricas: precisão e recall da extração; recall@k da recuperação; taxa de classificação correta medido/citado.
- Resultados reportados no README final.

### Escopo do MVP

**Dentro:**
- 60–100 artigos open-access (EGU/Copernicus, arXiv, Zenodo) sobre rochas siliciclásticas.
- Extração de Vp, Vs, densidade e porosidade.
- Filtros, tabela, scatter e rastreabilidade até o trecho.

**Fora (por enquanto):**
- Valores lidos de figuras.
- Carbonatos e outras litologias.
- Upload de PDF próprio e sobreposição de dados de laboratório.
- Modelagem preditiva, grafos de conhecimento e agentes.

---

## 3. Limitações e riscos conhecidos

- **Disponibilidade de dados:** não é certo que artigos OA tenham tabelas suficientes para um scatter denso. É o principal risco do projeto.
- **Extração:** tabelas mal formatadas, escaneadas ou com unidades ambíguas vão gerar erros; equações e figuras estão fora do alcance do RAG de texto.
- **Licenciamento:** usar apenas conteúdo com licença que permita processamento (ex.: CC BY 4.0 da EGU). Dados do Volve (Equinor) ficam de fora por causa da licença contestada e do requisito de registro.
- **Novidade não confirmada:** a pesquisa inicial foi superficial.

## 4. Primeiro passo (teste de viabilidade, ~2 dias)

1. Baixar ~20 artigos OA candidatos.
2. Extrair manualmente ~30 valores com proveniência.
3. Rodar um parser e uma extração ingênua e comparar com o gold manual.
4. Decidir: seguir com o RockPhys Atlas ou migrar para a alternativa (assistente de documentação/código para bibliotecas geofísicas open source).

## 5. Roadmap resumido

1. Dados: curadoria do corpus, schema e gold set.
2. Pipeline RAG: parsing, chunking, busca híbrida, extração validada.
3. Backend FastAPI.
4. Frontend Vue 3.
5. Docker Compose.
6. Avaliação (extração e recuperação).

