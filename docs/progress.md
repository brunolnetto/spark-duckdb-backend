# Progresso do projeto

## Estado atual
Fase 1 — configuração da extensão e tradução tipada de expressões iniciadas; runtime e offload ainda não implementados.

## Concluído
- Especificação, licença Apache-2.0 e matriz de versões fixadas.
- README e estrutura inicial do repositório.
- Build sbt multi-project com projetos `extension`, `sparkHooksSpike` e `arrowExportSpike`.
- Dependências Spark/Arrow no escopo `Provided`; DuckDB JDBC e Arrow C Data como dependências empacotadas.
- Spike #9: probe de ColumnarRule, SparkPlugin, scan simples, DPP candidato e observação pós-ação dos splits; ADRs propostos 0001 e 0002.
- Spike #10: Arrow C Data stream para ColumnarBatch, com ADR proposto 0003 e adapter de vetores emprestados.
- #18: parser tipado de configuração, defaults seguros, validação estrita e documentação dos escopos session/executor.
- #23: IR SQL tipada, allowlist conservadora de expressões Catalyst, emissor com escaping e testes unitários de tradução/fallback.

## Em andamento
- #9 e #10: probes escritos, mas validação runtime com a distribuição Spark/Arrow fixada pendente.
- #12: imagens e cluster Docker Compose; PR aberto e execução Docker pendente.
- #18 e #23: revisão e execução dos testes unitários pendentes.

## Não comprovado
Não há evidência experimental de compatibilidade Arrow ou de disponibilidade temporal dos splits no planejamento. Runtime DuckDB em executores, integração do tradutor ao planejamento, offload e ganhos de desempenho ainda não estão confirmados.
