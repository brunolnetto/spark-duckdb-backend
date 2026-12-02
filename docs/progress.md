# Progresso do projeto

## Estado atual

A fundação do build, a configuração da extensão e os probes de pré-requisito foram implementados. Em 2026-11-30, os probes foram executados com Spark 4.1.4 em Linux/amd64: a matriz Spark hooks/DPP passou nas quatro combinações AQE/codegen e o export Arrow passou com Arrow Java 18.3.0 e DuckDB JDBC 2.0.1.0. A validação ARM64 permanece pendente (#51). O caminho feliz de inicialização, setup/build e teardown seletivo foram validados em Docker real; os caminhos de falha do readiness gate e a persistência de volumes ainda não. Runtime DuckDB de produção e scan offload não estão implementados.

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

**Validado em Docker real** (evidências registradas nas issues):

- 2026-11-30 (#13): master e History Server healthy; dois workers registrados como `ALIVE` (2/2). Somente caminho feliz.
- 2026-12-02 (#14): `make setup` executado duas vezes sem alterar `.env`; build no builder com `sbt test` (18 testes, 3 suítes, 0 falhas) e `extension/assembly`.
- 2026-12-02 (#15): `destroy` e `verify-clean` em projeto completo e após inicialização parcial; recurso Docker alheio sobreviveu; `.env` e `reports/` preservados.

**Validação operacional pendente:** cluster parcial, diagnóstico de timeout e reinício (#13); ownership dos volumes e persistência após `down`/`up` (#50); testes automatizados de infraestrutura (#16). Não declarar o ciclo de vida validado em condições de falha antes disso.

## Em andamento

- #51: repetir o probe Arrow e o cluster Compose em Linux/arm64 antes de qualquer declaração de suporte multiplataforma (critério movido de #10).
- #52: spike sobre a disponibilidade dos splits no momento da decisão de substituição; pré-requisito de #24.
- #13: validar em Docker real os caminhos de falha de readiness/status.
- #49: confirmar `sbt compile` e `sbt test assembly` no commit integrado do `main`.
- #16–#17: testes de infraestrutura e CI dependem da validação de #13.

## Não comprovado

- Disponibilidade segura dos splits no momento da decisão de substituição durante o planejamento (#52).
- Runtime DuckDB de produção nos executores, integração completa com ColumnarBatch, scan/filter/projection offload, fallback sob falhas, comportamento sob concorrência e ganhos de desempenho.
- Compatibilidade Arrow em Linux/arm64.
- Ciclo de vida Docker operacional e seguro em condições de falha.

A evidência experimental não deve ser extrapolada além das versões, arquitetura e momento de execução efetivamente testados.