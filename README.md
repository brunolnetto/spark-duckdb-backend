# Spark + DuckDB Backend

Prova de conceito de um backend de execução local para Apache Spark, usando DuckDB embutido na JVM dos executores.

## Objetivo

Manter o Spark responsável por Catalyst, Adaptive Query Execution (AQE), planejamento, shuffle, escalonamento, retries e coordenação. O DuckDB deverá executar somente fragmentos locais elegíveis do plano físico, inicialmente scan Parquet, filtro e projeção. A saída deverá retornar ao Spark como batches colunares baseados em Arrow.

O projeto prioriza **correção, semântica explícita e fallback seguro** antes de desempenho.

## Restrições de arquitetura

- Nenhum Python no caminho de dados ou nos workers.
- O offload será decidido durante o planejamento; falhas em runtime devem falhar a task, sem reexecução silenciosa pelo Spark.
- Qualquer subplano cuja semântica ou elegibilidade não esteja comprovada deve permanecer no Spark.
- A extensão deve ser desligável por configuração.
- Execução local, sem dependência de cloud, credenciais ou serviços externos.
- Imagens, versões e recursos Docker devem ser reproduzíveis e isolados por projeto.

## Estado

**Estado: em construção.**

A especificação completa está em [long-term-prompt.md](long-term-prompt.md). A matriz de versões e proveniência está em [docs/versions.md](docs/versions.md). O contrato de build está em [docs/build.md](docs/build.md).

Ainda não há uma extensão executável, cluster Compose, suíte de integração ou resultados de benchmark. Não interprete a estrutura inicial como evidência de execução.

## Estrutura

- `docker/`: imagens, configuração do Spark e serviços.
- `extension/`: plugin, regras, plano físico, tradução SQL e runtime Scala.
- `spikes/`: experimentos isolados dos hooks Spark e do intercâmbio Arrow.
- `jobs/`: jobs de exemplo.
- `datagen/`: geração de dados e manifestos.
- `bench/`: consultas, runner e relatórios de benchmark.
- `scripts/`: ferramentas de diagnóstico e ciclo de vida.
- `tests/`: testes de integração, caos e infraestrutura.
- `docs/`: arquitetura, semântica, operação, roadmap e ADRs.
- `reports/`: resultados gerados, preservados fora do ciclo de teardown.

## Desenvolvimento

O build usa sbt e lê versões de [versions.env](versions.env).

```bash
sbt test
sbt extension/assembly
```

Consulte [docs/build.md](docs/build.md) para o escopo das dependências e os comandos dos spikes. Os comandos Docker/cluster serão fornecidos pela infraestrutura da issue #12.

## Licença

Apache License 2.0. Consulte [LICENSE](LICENSE).
