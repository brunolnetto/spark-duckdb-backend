# Spark + DuckDB Backend

Prova de conceito de um backend de execução local para Apache Spark, usando DuckDB embutido na JVM dos executores.

## Objetivo

Manter o Spark responsável por Catalyst, Adaptive Query Execution (AQE), planejamento, shuffle, escalonamento, retries e coordenação. O DuckDB deverá executar somente fragmentos locais elegíveis do plano físico, inicialmente scan Parquet, filtro e projeção. A saída deverá retornar ao Spark como batches colunares baseados em Arrow.

O projeto prioriza **correção, semântica explícita e fallback seguro** antes de desempenho.

## Quickstart local

Requisitos no host: Docker Engine com Docker Compose v2, `curl` e `jq`. Java 17, sbt e Spark 4.1.4 são fornecidos pelas imagens.

```bash
make doctor
make setup
make up
make status
```

O `make setup` cria `.env` apenas quando o arquivo ainda não existe, valida a configuração do Compose e constrói as imagens de runtime e builder. O cluster inicia com um master, a quantidade configurada de workers e o History Server. O alvo `make up` só termina com sucesso depois que o master reporta todos os workers esperados como `ALIVE`.

As interfaces publicadas no host são limitadas a loopback:

- Spark Master UI: `http://127.0.0.1:8080`
- Spark History UI: `http://127.0.0.1:18080`
- Master RPC: `spark://127.0.0.1:7077`

As UIs dos workers permanecem internas à rede Compose.

## Desenvolvimento e builder

O build usa sbt e lê a matriz fixada em [versions.env](versions.env). Para executar os comandos dentro do ambiente com toolchain isolada:

```bash
make builder
sbt test
sbt extension/assembly
```

O builder contém Java 17, sbt e Spark 4.1.4. O repositório é montado em `/workspace`; os caches sbt/Ivy e os diretórios de dados, event logs, trabalho e temporários DuckDB usam volumes persistentes.

Consulte [docs/build.md](docs/build.md) para o escopo das dependências e os comandos dos spikes.

## Ciclo de vida

```bash
make logs
make logs S=spark-worker
make down
make up
```

`make down` remove containers, rede e serviços órfãos do projeto, mas preserva os volumes nomeados. A destruição explícita dos dados/volumes pertence a uma operação separada e não é implementada por esse alvo. Não use comandos globais de prune.

## Recursos e persistência

O perfil padrão é dimensionado para uma máquina de aproximadamente 8 cores e 16 GiB de RAM: dois workers, dois cores e 2 GiB de heap Spark por worker, com limites de container separados para acomodar overhead JVM/nativo. Os limites podem ser ajustados no `.env`.

Volumes nomeados isolam dados, event logs, spill/work do Spark, temporários DuckDB e caches do sbt/Ivy. Os recursos recebem labels do projeto para permitir que operações futuras identifiquem somente recursos pertencentes a este repositório.

Ajuste `SPARK_UID` e `SPARK_GID` no `.env` para corresponder ao usuário local em Linux/WSL e evitar arquivos de build com ownership inesperado.

## Restrições de arquitetura

- Nenhum Python no caminho de dados ou nos workers.
- O offload será decidido durante o planejamento; falhas em runtime devem falhar a task, sem reexecução silenciosa pelo Spark.
- Qualquer subplano cuja semântica ou elegibilidade não esteja comprovada deve permanecer no Spark.
- A extensão deve ser desligável por configuração.
- Execução local, sem dependência de cloud, credenciais ou serviços externos.
- Imagens, versões e recursos Docker devem ser reproduzíveis e isolados por projeto.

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

## Documentação e estado

A especificação completa está em [long-term-prompt.md](long-term-prompt.md). Consulte também [docs/versions.md](docs/versions.md), [docs/build.md](docs/build.md), [docs/configuration.md](docs/configuration.md) e [docs/operations.md](docs/operations.md).

**Estado: em construção.** O build, os probes, o parser de configuração e a infraestrutura local têm implementações em revisão ou integradas. A infraestrutura Docker/Compose ainda precisa de validação de build e execução em runtime. Não há evidência experimental de offload DuckDB nem de ganhos de desempenho.

## Licença

Apache License 2.0. Consulte [LICENSE](LICENSE).
