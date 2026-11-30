# Progresso do projeto

## Estado atual

A fundação do build, a configuração da extensão e os probes de pré-requisito foram implementados. Em 2026-11-30, os probes foram executados com Spark 4.1.4 em Linux/amd64: a matriz Spark hooks/DPP passou nas quatro combinações AQE/codegen e o export Arrow passou com Arrow Java 18.3.0 e DuckDB JDBC 2.0.1.0. A validação ARM64 do Arrow permanece pendente. A infraestrutura Docker está implementada em código, mas ainda precisa de validação operacional. Runtime DuckDB de produção e scan offload não estão implementados.

## Concluído no repositório

- Especificação técnica, licença Apache-2.0 e matriz de versões fixadas.
- README e estrutura inicial do repositório.
- Build sbt multi-project com projetos `extension`, `sparkHooksSpike` e `arrowExportSpike`.
- Dependências Spark/Arrow no escopo `Provided`; DuckDB JDBC e Arrow C Data como dependências empacotadas.
- #9: ColumnarRule, SparkPlugin, AQE, DPP e observação pós-ação dos splits validados em Spark 4.1.4 nas quatro combinações AQE/whole-stage-codegen. DPP observou exatamente os grupos `{1, 3, 5}`; callbacks de init/shutdown do plugin foram observados nos dois executores. **Limite:** os splits foram materializados após a ação; sua disponibilidade segura durante o planejamento permanece não provada. Scan offload permanece desabilitado/fallback.
- #10: export Arrow validado em Linux/amd64 com 4.097 linhas em 9 batches; allocator passou de 217 bytes antes do fechamento para zero após fechar reader/result set. Compatibilidade ARM64 permanece pendente; não há declaração de suporte multiplataforma.
- #18: parser tipado de configuração, defaults seguros, validação estrita e documentação dos escopos session/executor.
- Runner integrado para construir os dois probes uma vez, executar a matriz AQE/codegen em quatro combinações e executar o probe Arrow. Evidências reproduzíveis em `reports/prerequisite-probes/`.

## Infraestrutura local (#12–#15)

A implementação contempla:

- Dockerfile multi-stage com distribuição Spark oficial verificada por SHA-512 e assinatura PGP.
- Compose com master, workers, History Server e builder opcional.
- Volumes nomeados, labels do projeto, limites de recursos e portas publicadas somente em loopback.
- Makefile com doctor, setup, build, up, readiness gate, status, logs, down, destroy e verify-clean.

**Validação operacional pendente:** configuração e build das imagens via Docker, inicialização e registro dos workers, estado parcial, diagnóstico de timeout, reinício, idempotência de setup e isolamento de destroy. Não declarar ciclo de vida validado antes desses testes em Compose real.

## Em andamento

- #10: repetir o probe Arrow em Linux/arm64 antes de qualquer declaração de suporte multiplataforma.
- #13–#15: validar em Docker real os comandos de readiness/status, setup/build e teardown seletivo; os critérios restantes estão nas issues correspondentes.
- #16–#17: testes de infraestrutura e CI dependem da validação de #13–#15.

## Não comprovado

- Disponibilidade segura dos splits no momento da decisão de substituição durante o planejamento.
- Runtime DuckDB de produção nos executores, integração completa com ColumnarBatch, scan/filter/projection offload, fallback sob falhas, comportamento sob concorrência e ganhos de desempenho.
- Compatibilidade Arrow em Linux/arm64.
- Ciclo de vida Docker operacional e seguro em condições de falha.

A evidência experimental não deve ser extrapolada além das versões, arquitetura e momento de execução efetivamente testados.