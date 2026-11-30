# Operação local

## Pré-requisitos do host

- Docker Engine ativo e Docker Compose v2.
- `curl` e `jq` para o health/readiness gate do cluster.

Java 17, sbt e Spark 4.1.4 são instalados nas imagens; não precisam existir no host.

## Setup e cluster

```bash
make doctor
make setup
make up
make status
```

`make setup` copia `.env.example` para `.env` somente quando `.env` não existe; nunca sobrescreve configurações locais. Em seguida, valida o Compose e constrói a imagem de runtime e a imagem builder.

`make up` sobe o master, o número configurado de workers e o History Server. Depois consulta a API JSON do master e só retorna sucesso quando o número esperado de workers está em estado `ALIVE`. O timeout padrão é 180 segundos e pode ser ajustado em `.env`.

## Endpoints e exposição

- Master RPC: `spark://127.0.0.1:7077` (porta publicada em loopback).
- Master UI: `http://127.0.0.1:8080`.
- History UI: `http://127.0.0.1:18080`.

Todas as publicações de porta usam explicitamente `127.0.0.1`. Worker UIs permanecem internas à rede Compose.

## Volumes e paths compartilhados

| Volume | Mount path |
|---|---|
| `spark-data` | `/data` |
| `spark-eventlog` | `/var/lib/spark/eventlog` |
| `spark-work` | `/var/lib/spark/work` |
| `duckdb-temp` | `/var/lib/duckdb/tmp` |
| `sbt-cache` | `/home/spark/.sbt` (builder) |
| `ivy-cache` | `/home/spark/.ivy2` (builder) |

Os volumes de dados, event log, work e DuckDB são montados no mesmo path absoluto em master, workers e builder.

## Recursos e ownership

O `.env.example` usa dois workers com 2 cores e 2 GiB de heap cada. O limite de memória do container worker é maior que o heap para acomodar overhead JVM/nativo. Master, workers, history e builder têm limites individuais de CPU/memória.

O UID/GID configurado por `SPARK_UID`/`SPARK_GID` é usado nas imagens runtime e builder. O padrão 1000:1000 corresponde ao usuário comum em Linux/WSL e permite que o builder escreva no workspace bind-mounted e nos volumes compartilhados sem gerar arquivos root-owned. Ajuste esses valores no `.env` para o UID/GID real do host.

O projeto Compose, serviços, rede, volumes e imagens recebem o label `io.github.brunolnetto.spark-duckdb-backend.project`. Não use comandos globais de prune.

## Builder

`make builder` executa um shell descartável no serviço builder (perfil `tools`). O workspace é montado em `/workspace`. O builder já contém Spark 4.1.4, Java 17 e sbt fixado; os diretórios de cache sbt/Ivy persistem em volumes próprios.

## Teardown

`make down` remove containers, rede e órfãos do projeto, mas preserva os volumes. A operação destrutiva `destroy`, incluindo verificação de ownership e preservação de `.env`/reports, pertence a uma issue posterior e não é implementada aqui.
