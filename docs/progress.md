# Progresso do projeto

## Estado atual

Fase 1 — fundação do build, probes e configuração da extensão estabelecida. A infraestrutura local tem comandos de ciclo de vida implementados; a execução Docker e os probes Spark/Arrow ainda precisam ser validados em runtime. Runtime DuckDB e offload não estão implementados.

## Concluído no repositório

- Especificação técnica, licença Apache-2.0 e matriz de versões fixadas.
- README e estrutura inicial do repositório.
- Build sbt multi-project com projetos `extension`, `sparkHooksSpike` e `arrowExportSpike`.
- Dependências Spark/Arrow no escopo `Provided`; DuckDB JDBC e Arrow C Data como dependências empacotadas.
- Spike #9: probe de ColumnarRule, SparkPlugin, scan simples, DPP candidato e observação pós-ação dos splits; ADRs 0001 e 0002.
- Spike #10: Arrow C Data stream para ColumnarBatch, com ADR 0003 e adapter de vetores emprestados.
- #18: parser tipado de configuração, defaults seguros, validação estrita e documentação dos escopos session/executor.
- Runner de validação dos pré-requisitos: build único, matriz AQE/codegen em quatro combinações e probe Arrow.

## Infraestrutura local (#12–#15)

- #12: Dockerfile multi-stage, Compose com master/workers/History Server/builder, volumes nomeados e labels.
- #13: readiness gate com contagem de workers `ALIVE`, diagnóstico por timeout e status individual dos workers.
- #14: doctor, setup, build, help e compilação/testes/assembly executados no builder sem depender do cluster ativo.
- #15: teardown restrito a containers, redes, volumes e imagens com o label exato do projeto; confirmação explícita, preservação de `.env` e `reports/`, e verificação pós-destroy.

**Validação operacional pendente:** `docker compose config --quiet`, build das imagens, inicialização do cluster, registro dos workers, exposição de portas, ownership dos volumes e persistência após down/up. Executar também os testes de isolamento de `destroy` antes de declarar o ciclo de vida validado.

## Em andamento

- #9 e #10: executar `SPARK_HOME=/opt/spark scripts/run-prerequisite-probes.sh` e registrar resultados de runtime.
- #13–#15: executar os comandos em Docker e validar a remoção seletiva com recursos alheios ao projeto.
- #12: validação operacional da infraestrutura Docker/Compose pendente.

## Não comprovado

Os scripts de probe e de lifecycle foram revisados estaticamente, mas não foram executados neste ambiente. Não há evidência experimental de compatibilidade Arrow ou de disponibilidade temporal dos splits no planejamento. Runtime DuckDB em executores, offload, comportamento sob falhas e ganhos de desempenho ainda não estão confirmados.

Atualize este documento com comandos exatos, resultados observados e limitações. Código escrito ou revisado estaticamente não deve ser registrado como comportamento validado.
