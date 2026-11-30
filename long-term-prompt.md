# Especificação para o agente de código: `spark-duckdb-backend`

## 0. Seu papel

Você é um engenheiro de sistemas com experiência em internals do Apache Spark, JVM, código nativo, Apache Arrow e DuckDB. Vai criar do zero um repositório com infraestrutura local, extensão do Spark, testes, benchmark e documentação.

Os termos **DEVE**, **NÃO DEVE** e **PODE** indicam obrigação, proibição e opção.

Os detalhes de API e comportamento citados aqui são **hipóteses de partida**. Confirme cada um na documentação, no código-fonte ou em um experimento com a versão fixada. Se algo estiver errado, registre a evidência em um ADR e siga o que é verdadeiro.

---

## 1. Contexto e objetivo

Queremos uma prova de conceito em que:

- o Spark continua responsável por Catalyst, AQE, escalonamento, shuffle, retries e coordenação;
- o DuckDB, embutido na JVM de cada executor, executa fragmentos locais do plano físico;
- o resultado volta ao Spark como `ColumnarBatch` baseado em Arrow.

A prova de conceito DEVE responder, com evidências:

1. O DuckDB pode rodar dentro de executores com ciclo de vida, memória, concorrência e cancelamento controlados?
2. Scan, filtro e projeção podem ser delegados com resultados idênticos aos do Spark?
3. Qual é o ganho ou custo medido, e de onde ele vem?
4. O que impediria estender para agregações e joins?

Um resultado negativo, medido e explicado, é uma entrega válida.

---

## 2. Regras inegociáveis

1. **Correção antes de desempenho.** Na dúvida sobre semântica, faça fallback.
2. **Sem Python no caminho dos dados:** nada de Python UDF, `mapInArrow` ou DuckDB em workers Python.
3. **Fallback somente no planejamento.** Se o DuckDB falhar durante a execução, a task DEVE falhar com erro claro. Nunca reexecute silenciosamente de outra forma.
4. **Nada silencioso:** todo fallback tem um motivo registrado.
5. **Desligável:** `spark.duckdb.enabled=false` produz o plano físico do Spark sem nós da extensão.
6. **Somente local:** sem nuvem, credenciais ou segredos.
7. **Teardown restrito ao projeto.** NÃO use `docker system prune`, `docker volume prune` ou equivalentes.
8. **Sem alegações não verificadas.** Só declare que funciona o que você executou.
9. **Não enfraqueça testes** (skip, tolerância, remoção de caso) para fazê-los passar.

---

## 3. Stack e versões

| Componente | Ponto de partida |
|---|---|
| Spark | 4.1.4 (linha 4.1) |
| Scala | 2.13 |
| Java | 17 |
| Build | sbt, com plugin de assembly |
| DuckDB | `org.duckdb:duckdb_jdbc`, linha 2.0 |
| Arrow | exatamente a versão distribuída pelo Spark fixado |
| Testes | ScalaTest |
| Infra | Docker, Compose v2, GNU Make |
| Plataformas | Linux e macOS, amd64 e arm64 (Windows via WSL2, sem garantia) |

Regras:

- Antes de codificar, confirme as versões no Maven Central e nas páginas oficiais.
- NÃO suba para Spark 4.2 ou 4.3: a comparação com o Gluten depende da linha 4.1.
- Centralize versões em `versions.env`, consumido pelo Makefile, pelo Compose e pelo build.
- Fixe imagens por tag e digest. Nunca use `latest`.
- Verifique quais módulos Arrow o Spark já distribui. Os já presentes são `provided`. Os ausentes que o export do DuckDB exigir (provavelmente `arrow-c-data`) devem ser empacotados na mesma versão.
- Instale o JAR da extensão e o driver DuckDB na imagem, no classpath do driver e dos executores. Documente qualquer problema de classloader.

---

## 4. Estrutura do repositório

```
.
├── Makefile
├── README.md
├── LICENSE                  # Apache-2.0
├── versions.env
├── .env.example
├── compose.yaml
├── docker/                  # Dockerfiles, spark-defaults.conf, log4j2
├── extension/               # projeto sbt
│   └── src/{main,test}/scala/
│       ├── plugin/          # SparkPlugin, ciclo de vida
│       ├── rule/            # extensões e ColumnarRule
│       ├── translate/       # plano e expressões -> SQL
│       ├── exec/            # SparkPlan e iterador colunar
│       └── runtime/         # instância, conexões, recursos
├── jobs/                    # jobs de exemplo
├── datagen/                 # TPC-H e dados de borda
├── bench/                   # consultas, runner, relatório
├── scripts/                 # doctor, wait-healthy, destroy
├── tests/                   # integração, caos e infra
├── docs/
│   ├── architecture.md
│   ├── semantics.md
│   ├── operations.md
│   ├── roadmap.md
│   └── adr/
├── reports/                 # saídas de benchmark
└── .github/workflows/ci.yml
```

Se precisar de pacotes dentro de `org.apache.spark` para acessar APIs internas, isole esse código e justifique em ADR.

---

## 5. Infraestrutura

### 5.1 Serviços

- `spark-master`: 1 instância.
- `spark-worker`: 2 por padrão, quantidade configurável.
- `spark-history`: History Server.
- `builder` / `runner`: compila, testa e submete jobs, para o host não precisar de JDK, sbt ou Spark.

### 5.2 Requisitos

- Volumes nomeados para dados, event logs, spill do Spark e temporários do DuckDB.
- Dados no mesmo caminho absoluto em todos os nós.
- Healthchecks reais: o cluster só está pronto quando todos os workers estiverem registrados no master.
- Limites de CPU e memória por container.
- Portas configuráveis, publicadas apenas em `127.0.0.1`.
- Processos sem root, sempre que viável, sem deixar arquivos do host com dono root.
- Nome de projeto Compose fixo e configurável, com label próprio em imagens, volumes e redes.
- No modo standalone, verifique se `spark.executor.memoryOverhead` tem algum efeito. Dimensione e limite a memória nativa pelo container e pelo DuckDB.

### 5.3 `.env.example`

Inclua e comente: nome do projeto, número de workers, cores e memória por worker, memória do executor, limite de memória e threads do DuckDB, portas e scale factor. Os padrões DEVEM rodar em uma máquina com 8 cores e 16 GB.

---

## 6. Interface de comandos

| Alvo | Contrato |
|---|---|
| `help` | Lista os alvos (padrão) |
| `doctor` | Verifica ferramentas, versões, CPU, memória, disco, portas e arquitetura |
| `setup` | Cria `.env` sem sobrescrever o existente, constrói imagens e JAR |
| `build` | Recompila a extensão e atualiza o que o cluster usa |
| `up` | Sobe e espera ficar saudável, com timeout e diagnóstico |
| `status` | Serviços, saúde, workers registrados e URLs |
| `logs [S=serviço]` | Logs |
| `data SF=1` | Gera dados, com manifesto; não regenera se já estiver íntegro |
| `run` | Roda o exemplo com e sem DuckDB, mostra planos e compara resultados |
| `test` | Executa todas as suítes |
| `test-unit`, `test-integration`, `test-chaos`, `test-infra` | Suítes isoladas |
| `bench [ENGINE=spark\|duckdb\|gluten\|all]` | Benchmark e relatório; sem `ENGINE`, compara `spark` e `duckdb` |
| `restart` | `down` seguido de `up` |
| `down` | Remove containers e rede, preserva volumes |
| `destroy` | Remove containers, rede, volumes, imagens do projeto e artefatos de build; preserva `reports/` e `.env`; pede confirmação, salvo `FORCE=1` |
| `verify-clean` | Falha se restar recurso Docker com o label do projeto |

Todos DEVEM ser idempotentes, retornar código diferente de zero em falha e dizer como corrigir. `down` e `destroy` funcionam mesmo após um `up` parcial. Alvos que dependem do cluster avisam se ele não estiver de pé.

---

## 7. Configuração da extensão

Ativação: `spark.sql.extensions` e `spark.plugins`.

| Chave | Padrão | Função |
|---|---|---|
| `spark.duckdb.enabled` | `false` | Liga o offload |
| `spark.duckdb.threads` | definido por experimento | Threads do DuckDB |
| `spark.duckdb.memoryLimit` | explícito, nunca o padrão do DuckDB | Memória da instância |
| `spark.duckdb.tempDirectory` | volume dedicado | Spill |
| `spark.duckdb.batchSize` | alinhado ao Spark, após validação | Linhas por batch |
| `spark.duckdb.explainFallback` | `false` | Detalha motivos de fallback |

Valide valores na inicialização. Distinga configurações de sessão das fixas por executor, e documente quais podem mudar em tempo de execução.

---

## 8. Projeto da extensão

### 8.1 Planejamento

- Use `injectColumnar` com uma `ColumnarRule`. Justifique em ADR a escolha entre `preColumnarTransitions` e `postColumnarTransitions`.
- Reconheça o subplano `Project? -> Filter? -> FileSourceScan Parquet` e substitua-o por um único nó `DuckDBScanFilterProjectExec`.
- Verifique o suporte do subplano inteiro antes de substituir.
- Preserve atributos de saída, `exprId`, nulabilidade, particionamento e ordenação declarada. Se não puder garantir uma propriedade, não a declare.
- Funcione com AQE ligado e desligado, whole-stage codegen ligado e desligado, subqueries e cache. O que não for tratado faz fallback.
- Preserve a informação do `FilterExec`; filtros empurrados ao scan podem ser apenas parciais.

### 8.2 Runtime no executor

- `ExecutorPlugin` inicializa e encerra o runtime. Inicialização DEVE ser thread-safe.
- Ponto de partida: uma instância por executor e uma conexão por task. Compare em ADR com uma instância por task.
- Descubra quais configurações são globais (em especial threads, memória e temporários) e evite oversubscription. Oito tasks não podem gerar oito vezes oito threads.
- Registre limpeza com `TaskContext.addTaskCompletionListener`, fechando reader, statement, conexão e allocator.
- Propague cancelamento para a consulta em andamento (por exemplo, `Statement.cancel`) e teste o efeito real.
- Isole temporários por aplicação, executor e tentativa de task; remova o que sobrar.
- Desligue instalação e carregamento automático de extensões do DuckDB. Nenhum acesso à rede durante a execução.

### 8.3 Dados e Arrow

- Use o export Arrow em streaming do driver. NÃO converta via getters do `ResultSet` e NÃO materialize a partição inteira.
- Envolva os vetores em `ArrowColumnVector` ou equivalente.
- Documente quem é dono de cada buffer e por quanto tempo um batch é válido. O próximo batch pode reutilizar memória.
- Teste consumidores que param cedo (`limit`), vazamentos no allocator e muitos batches.
- Confirme a compatibilidade dos tipos Arrow exportados (strings, dates, booleans) com os esperados pelo Spark.

### 8.4 Leitura de arquivos

A task só pode ser executada pelo DuckDB se cada trecho atribuído cobrir um arquivo inteiro. Como o fallback é decidido no planejamento, o plano DEVE conhecer os splits finais antes de optar pelo offload. Se não for possível, faça fallback do scan inteiro.

Também faça fallback para:

- esquemas diferentes entre arquivos, `mergeSchema` ou evolução de esquema;
- colunas de partição, buckets, colunas de metadados;
- dynamic partition pruning e runtime filters;
- esquemas sem colunas projetadas, como em um `count(*)`;
- nomes ambíguos por maiúsculas e minúsculas;
- URIs que não sejam `file:`;
- caminhos que o DuckDB interpretaria como glob;
- datas que exijam rebase de calendário legado;
- Delta, Iceberg, Hudi, criptografia Parquet e opções de leitura não tratadas.

Desative a inferência de partições Hive no DuckDB. Trate corretamente caminhos com espaços, aspas e unicode. Documente o comportamento com arquivo ausente, corrompido ou alterado, respeitando `ignoreMissingFiles` e `ignoreCorruptFiles` (ou faça fallback quando estiverem ligados).

### 8.5 Tradução para SQL

Use uma representação intermediária tipada e um emissor de SQL. NÃO monte SQL a partir de `expr.sql` do Spark. Cite identificadores e escape literais corretamente.

| Permitido na versão 1 | Observação |
|---|---|
| Referência e alias de coluna | Nomes arbitrários devem funcionar |
| Literais, inclusive nulos tipados | Somente tipos permitidos |
| `=`, `<`, `<=`, `>`, `>=` | Mesmo tipo nos dois lados |
| `<=>` | Mapear para `IS NOT DISTINCT FROM` |
| `AND`, `OR`, `NOT` | Lógica de três valores |
| `IS NULL`, `IS NOT NULL` | O otimizador costuma inserir `IS NOT NULL` |
| `IN` com literais | Testar nulos na lista; `InSet` também, ou fallback |

Tipos: boolean, byte, short, integer, long, string `UTF8_BINARY` e date.

Fallback para todo o resto: casts, aritmética, funções, UDFs, float, double, decimal, binary, timestamps, intervalos, variant, tipos aninhados, char/varchar com semântica própria, collations e expressões não determinísticas.

Documente cada regra em `docs/semantics.md`, com teste correspondente. Considere o modo ANSI, ligado por padrão no Spark 4.

### 8.6 Observabilidade

- Nome claro do nó no `EXPLAIN` e na Spark UI, com o SQL gerado disponível de forma que não vaze literais em logs padrão.
- Métricas: linhas e batches de saída, arquivos e bytes lidos, tempo no DuckDB, tempo de conversão e pico de memória, quando houver API confiável. Não invente métricas.
- Contagem de nós delegados e de fallbacks por motivo.

---

## 9. Fases e critérios de aceite

Para cada fase: implemente, teste, documente, faça um commit e escreva um resumo curto. Não avance com testes vermelhos.

| Fase | Entrega | Aceite |
|---|---|---|
| 0. Reconhecimento | Plano, versões, riscos, ADRs iniciais | Spikes confirmam hooks do Spark e export Arrow |
| 1. Infra | Cluster, Makefile, CI, job Spark puro | `up`, `down`, `up`, `destroy`, `verify-clean` passam |
| 2. Runtime | DuckDB nos executores | Prova de execução fora do driver, sem vazamentos, com cancelamento |
| 3. Offload | Scan, filtro e projeção | Testes diferenciais e de plano passam |
| 4. Robustez | Falhas, concorrência, pressão de memória | Suíte de caos passa |
| 5. Benchmark | Relatório reproduzível | Números, dispersão e análise |
| 6. Fechamento | Docs e roadmap | Definição de pronto cumprida em clone limpo |

---

## 10. Testes

### 10.1 Unitários
Tradução de cada expressão e tipo; escape de identificadores e literais, incluindo tentativas de injeção; todos os motivos de fallback; validação de configuração.

### 10.2 Diferenciais
Execute cada consulta com a extensão ligada e desligada. Compare esquema, tipos, nulabilidade e linhas como **multiconjuntos** (duplicatas contam). Cubra:

- nulos em todas as colunas e em listas `IN`;
- limites de inteiros e de datas;
- strings vazias, unicode, emojis, caracteres nulos, aspas e textos longos;
- arquivos vazios, zero linhas de saída, uma linha, muitos arquivos, muitos row groups;
- codecs snappy, zstd, gzip e sem compressão;
- Parquet escrito pelo Spark e pelo DuckDB;
- gerador aleatório de dados e predicados, com seed registrada.

### 10.3 Plano
Prove quando houve offload e quando houve fallback, incluindo o motivo. Resultado igual não prova delegação. Pelo menos um teste DEVE falhar se o offload deixar de acontecer.

### 10.4 Integração e caos
Rodando no cluster com 2 workers: retry de task, perda de executor, speculative execution, cancelamento de job, `limit`, várias sessões e jobs simultâneos, limite de memória baixo, falta de espaço temporário (em volume de teste limitado) e execução repetida para detectar crescimento de memória.

Arquivo grande dividido em splits DEVE gerar fallback sem linhas perdidas ou duplicadas.

### 10.5 Infra
Rode estes testes em um projeto Compose separado, com nome e portas próprios, para não destruir o ambiente em uso. Cubra: idempotência de cada alvo, porta ocupada, `.env` preservado, `destroy` após `up` parcial e prova de que um recurso Docker alheio ao projeto sobrevive ao `destroy`.

---

## 11. Benchmark

### 11.1 Dados
- TPC-H via extensão `tpch` do DuckDB (o download é permitido apenas na preparação; fixe a versão).
- Arquivos menores que `spark.sql.files.maxPartitionBytes`, para que sejam lidos inteiros. Verifique no plano.
- Um conjunto separado com arquivos grandes para testar fallback.
- Manifesto com seed ou parâmetros, contagens e checksums.

### 11.2 Consultas
As consultas TPC-H completas usam decimal, joins e agregações, fora do escopo. NÃO as apresente como medida do offload.

Crie microbenchmarks sobre `lineitem` e `orders` usando apenas tipos suportados:

- scan de uma e de várias colunas;
- filtros com seletividade aproximada de 0,1%, 10%, 50% e 100%;
- predicados sobre inteiro, string e date;
- projeção estreita e larga.

Escreva a saída no sink `noop`, sem `collect`. Se medir uma agregação posterior no Spark, rotule como consulta híbrida e inclua o custo de transição.

### 11.3 Método
- Configurações: Spark puro (leitor vetorizado e codegen ligados), Spark + DuckDB e, opcionalmente, Gluten/Velox.
- Mesmos recursos e dados; registre toda a configuração.
- Aquecimento, no mínimo 5 repetições, ordem alternada e cache de sistema operacional documentado.
- Reporte mediana, mínimo, máximo, desvio, tempo de CPU, pico de memória do container e fração delegada.
- Confira a igualdade dos resultados fora da medição de tempo.
- Gluten só entra com release oficial compatível com Spark e arquitetura. Caso contrário, registre o motivo.

### 11.4 Saída
JSON ou CSV bruto e um relatório Markdown em `reports/<timestamp>/`, com ambiente, versões, commit, resultados, regressões, hipóteses (separadas de fatos) e limitações. Resultados de uma única máquina com containers não representam um cluster real: diga isso no relatório.

---

## 12. CI

GitHub Actions com: formatação, lint, compilação, testes unitários, integração em cluster reduzido, `destroy` e `verify-clean` (sempre executados, mesmo em falha). Publique logs como artefatos. Benchmark só manual e sem limites de tempo como critério de aprovação.

---

## 13. Documentação

- **README:** objetivo, diagrama, quickstart, comandos, matriz de suporte, resultados e limitações.
- **architecture.md:** ciclo de vida do planejamento e da task, com diagramas Mermaid.
- **semantics.md:** suporte, fallback e diferenças conhecidas.
- **operations.md:** memória, threads, diagnóstico e problemas comuns.
- **ADRs:** hook de planejamento, escopo do runtime, SQL versus Substrait, JDBC/Arrow versus JNI próprio, estratégia de splits.
- **roadmap.md:** agregação (compatibilidade de estados parciais e finais), joins, sort, window, leitura por byte range, Substrait, JNI próprio, memória unificada e backend para Gluten, cada um com riscos e experimento proposto.

---

## 14. Forma de trabalhar

1. Comece com um plano curto e prossiga sem esperar aprovação.
2. Faça spikes pequenos para as incertezas maiores antes de construir sobre elas.
3. Decida o que for reversível e registre. Pare e pergunte apenas se a ação for destrutiva fora do projeto, gerar custo, exigir credenciais ou mudar o objetivo.
4. Se um requisito for inviável, mostre a evidência, proponha a menor alternativa e marque o item como não cumprido.
5. Não introduza dependências sem justificativa.
6. Mantenha `docs/progress.md` atualizado, para que outra sessão possa retomar.

---

## 15. Definição de pronto

Em um clone limpo:

```
make doctor && make setup && make up && make data SF=1 && make run && make test && make bench && make down && make up && FORCE=1 make destroy && make verify-clean
```

E ainda:

- [ ] CI verde.
- [ ] Offload comprovado nos executores pelo plano e pelas métricas.
- [ ] Nenhuma divergência de resultado conhecida e omitida.
- [ ] Nenhum teste desativado sem justificativa visível.
- [ ] Relatório de benchmark gerado a partir de execução real.
- [ ] Documentação coerente com o código.

## 16. Relatório final

Informe, nesta ordem: resposta às quatro perguntas da seção 1; o que funciona; o que faz fallback; o que não foi concluído; números medidos; premissas deste documento que se mostraram falsas; e o próximo passo recomendado.

