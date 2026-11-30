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

## Quickstart local

Requisitos no host: Docker Engine com Compose v2, `curl` e `jq`. O JDK, sbt e Spark são fornecidos pelo builder/runtime containers.

```bash
make doctor
make setup
make up
make status
```

O `make setup` cria `.env` apenas quando o arquivo ainda não existe, valida o Compose e constrói a imagem Spark/runtime e o builder. O cluster inicia com um master, dois workers e o History Server. O alvo `make up` só termina com sucesso após o master reportar todos os workers como `ALIVE`.

Interfaces locais:
- Spark Master UI: `http://127.0.0.1:8080`
- Spark History UI: `http://127.0.0.1:18080`

As portas publicadas são limitadas a loopback. As UIs dos workers não são publicadas no host.

## Builder container

```bash
make builder
```

Abre um shell no builder com Java 17, sbt fixado e Spark 4.1.4. O repositório é montado em `/workspace`; dados, event logs, diretórios de trabalho e temporários DuckDB usam os mesmos caminhos absolutos em master, workers e builder.

Ajuste `SPARK_UID` e `SPARK_GID` no `.env` para corresponder ao usuário local em Linux/WSL, evitando arquivos de build pertencentes a root ou a um UID inesperado.

## Ciclo de vida

```bash
make logs
make logs S=spark-worker
make down
make up
```

`make down` remove containers e a rede do projeto, mas preserva os volumes nomeados. A destruição dos dados/volumes é tratada por uma issue específica e não é implementada por este alvo.

## Recursos e persistência

O perfil padrão é dimensionado para uma máquina de aproximadamente 8 cores e 16 GiB de RAM: dois workers, dois cores e 2 GiB de heap Spark por worker, com limites de container separados para overhead nativo. Os limites podem ser ajustados em `.env`.

Volumes nomeados isolam dados, event logs, spill/work do Spark, temporários DuckDB e caches do sbt/Ivy. Todos recebem um label próprio do projeto para permitir que as operações futuras identifiquem apenas recursos pertencentes a este repositório.

## Estado

**Estado: em construção.** A infraestrutura e o builder são a primeira base operacional, não a prova de que o backend DuckDB já executa no cluster.

A especificação completa está em [long-term-prompt.md](long-term-prompt.md). A matriz de versões está em [docs/versions.md](docs/versions.md), e o build em [docs/build.md](docs/build.md).

## Licença

Apache License 2.0. Consulte [LICENSE](LICENSE).
