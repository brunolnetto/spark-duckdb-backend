# Progresso do projeto

## Estado atual

Fase 0 — reconhecimento e fundação. Esta PR prepara a infraestrutura local, mas Docker build e execução do cluster ainda precisam de validação.

## Integrado em main antes desta PR

- Especificação técnica, licença Apache-2.0 e matriz de versões Spark/Scala/Java/Arrow/DuckDB.
- README inicial e esqueleto do repositório.

## PRs paralelas ainda não integradas

- PR #41 / issue #11 — build sbt multi-project e assembly.
- PR #42 / issue #9 — probe dos hooks Spark, plugin e split/DPP.
- PR #43 / issue #10 — probe DuckDB Arrow C Data para ColumnarBatch.

## Escopo desta PR

- Dockerfile multi-stage com distribuição Spark oficial verificada por SHA-512 e PGP.
- Compose com master, workers escaláveis, History Server e builder opcional.
- Volumes nomeados com paths compartilhados, labels, limites de recursos e portas loopback.
- Makefile e readiness gate baseado nos workers registrados no master.

## Não comprovado

O Dockerfile, Compose e scripts foram revisados estaticamente, mas **não foram executados neste ambiente**. Validar `docker compose config --quiet`, build, up, worker registration, down e persistência em linux/amd64 e linux/arm64. Não declarar as imagens ou o cluster funcionais até essa execução.

O build sbt e os spikes também permanecem pendentes até suas PRs serem integradas e executadas. Nenhum offload DuckDB ou ganho de desempenho está confirmado.
