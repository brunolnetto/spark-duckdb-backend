# Progresso do projeto

## Estado atual

Fase 0 — reconhecimento e fundação. Build sbt criado; os spikes têm workloads executáveis e aguardam execução.

## Concluído

- Especificação, licença Apache-2.0 e matriz de versões fixadas.
- README e estrutura inicial do repositório.
- Build sbt multi-project com projetos `extension`, `sparkHooksSpike` e `arrowExportSpike`.
- Dependências Spark/Arrow no escopo `Provided`; DuckDB JDBC e Arrow C Data como dependências empacotadas.
- Spike #9: probe de ColumnarRule, SparkPlugin, scan simples, DPP candidato e observação pós-ação dos splits; ADRs propostos 0001 e 0002.
- Spike #10: Arrow C Data stream para ColumnarBatch, com ADR proposto 0003 e adapter de vetores emprestados.

## Em andamento

- #9 — executar o probe com AQE e whole-stage codegen ligados e desligados; validar DPP e momento de materialização dos splits.
- #10 — executar contra Arrow 18.3.0; validar compatibilidade, ownership, fechamento antecipado e allocator.
- #11 — build, testes, scalafmt e assembly; execução real ainda pendente.
- #12 — imagens e cluster Docker Compose.

## Não comprovado

Os probes foram escritos e revisados estaticamente, mas não foram executados neste ambiente. Não há evidência experimental de compatibilidade Arrow ou de disponibilidade temporal dos splits no planejamento. Nenhum comportamento de offload ou ganho de desempenho está confirmado.
