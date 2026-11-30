# Progresso do projeto

## Estado atual

Fase 1 — fundação do build, probes e configuração da extensão estabelecida. A infraestrutura local está implementada em código, mas sua execução Docker ainda precisa ser validada. Runtime DuckDB e offload não estão implementados.

## Concluído no repositório

- Especificação técnica, licença Apache-2.0 e matriz de versões fixadas.
- README e estrutura inicial do repositório.
- Build sbt multi-project com projetos `extension`, `sparkHooksSpike` e `arrowExportSpike`.
- Dependências Spark/Arrow no escopo `Provided`; DuckDB JDBC e Arrow C Data como dependências empacotadas.
- Spike #9: probe de ColumnarRule, SparkPlugin, scan simples, DPP candidato e observação pós-ação dos splits; ADRs 0001 e 0002.
- Spike #10: Arrow C Data stream para ColumnarBatch, com ADR 0003 e adapter de vetores emprestados.
- #18: parser tipado de configuração, defaults seguros, validação estrita e documentação dos escopos session/executor.
- Runner integrado para construir os dois probes uma vez, executar a matriz AQE/codegen em quatro combinações e executar o probe Arrow.

## Infraestrutura local (#12)

A implementação da infraestrutura local contempla:

- Dockerfile multi-stage com distribuição Spark oficial verificada por SHA-512 e assinatura PGP.
- Compose com master, workers escaláveis, History Server e builder opcional.
- Volumes nomeados com paths compartilhados, labels do projeto, limites de recursos e portas publicadas somente em loopback.
- Makefile com diagnóstico, setup, build, subida, readiness gate, status, logs, teardown não destrutivo e builder.
- Readiness gate baseado na quantidade esperada de workers registrados como `ALIVE` no master.

**Validação pendente:** `docker compose config --quiet`, build das imagens, inicialização do cluster, registro dos workers, exposição de portas, ownership dos volumes e persistência após down/up. Repetir em linux/amd64 e linux/arm64 antes de declarar suporte às duas arquiteturas.

## Em andamento

- #9 e #10: implementação do runner pronta; executar `SPARK_HOME=/opt/spark scripts/run-prerequisite-probes.sh` e registrar os resultados de runtime.
- #12: validação operacional da infraestrutura Docker/Compose pendente.
- #18: revisão e execução dos testes unitários pendentes.

## Não comprovado

O runner não foi executado neste ambiente. Não há evidência experimental de compatibilidade Arrow ou de disponibilidade temporal dos splits no planejamento. Runtime DuckDB em executores, offload, comportamento sob falhas e ganhos de desempenho ainda não estão confirmados.

Atualize este documento com comandos exatos, resultados observados e limitações. Código escrito ou revisado estaticamente não deve ser registrado como comportamento validado.
