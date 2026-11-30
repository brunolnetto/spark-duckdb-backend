# Progresso do projeto

## Estado atual

Fase 0 — reconhecimento e fundação encerrada em nível de estrutura; build, spikes e infraestrutura local preparados, mas ainda aguardam validação executável.

## Concluído

- Especificação e licença Apache-2.0.
- Versões de Spark, Scala, Java, Arrow, DuckDB JDBC e sbt fixadas.
- README e esqueleto do repositório.
- Build sbt multi-project.
- Probe de hooks Spark e observação de splits.
- Probe de DuckDB JDBC Arrow C Data para ColumnarBatch.
- Dockerfile multi-stage com verificação SHA-512 e assinatura PGP da distribuição Spark.
- Compose com master, workers escaláveis, History Server e builder opcional.
- Volumes nomeados com paths compartilhados, labels de projeto, limites de recursos e portas publicadas apenas em loopback.
- Readiness gate que espera os workers registrados no master.

## Em validação

- #9 — executar com AQE/whole-stage on/off e DPP.
- #10 — executar com Arrow 18.3.0, validar ownership e allocator.
- #11 — executar sbt test, scalafmt e assembly no builder.
- #12 — executar docker compose config/build/up/down em amd64 e arm64; validar healthchecks, worker registration, recursos e persistência dos volumes.

## Não comprovado

Nenhum build, spike, Docker image build ou cluster start foi executado neste ambiente. A infraestrutura foi definida a partir dos contratos e versões fixados; não declarar que funciona até executar os comandos acima em uma máquina com Docker nas duas arquiteturas suportadas.

Nenhum offload DuckDB ou ganho de desempenho está confirmado.
