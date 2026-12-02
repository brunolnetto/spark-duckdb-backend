# Operação local

## Pré-requisitos do host

- Docker Engine ativo e Docker Compose v2.
- `curl` e `jq` para os health/readiness checks e inspeção do master.
- GNU Make e Bash.

Java 17, sbt e Spark 4.1.4 são instalados nas imagens; não precisam existir no host.

## Setup e build

```bash
make doctor
make setup
```

`make doctor` verifica Docker CLI, Compose v2, curl, jq e conectividade com o daemon. O comando não cria nem altera `.env`.

`make setup` cria `.env` somente quando ele ainda não existe; nunca sobrescreve configurações locais. Depois valida a configuração do Compose, constrói as imagens runtime/builder, executa os testes sbt e monta o JAR da extensão.

`make build` repete a construção das imagens e executa `sbt test extension/assembly` dentro do builder, sem exigir que o cluster esteja iniciado.

O alvo padrão do Make é `help`. A leitura opcional de `.env` ocorre somente quando o arquivo já existe; portanto, `make help` e `make doctor` não geram arquivos locais.

## Cluster e readiness

```bash
make up
make wait
make status
make logs
make logs S=spark-worker
make restart
```

`make up` sobe o master, o número configurado de workers e o History Server. Depois consulta a API JSON do master e só retorna sucesso quando o número esperado de workers está em estado `ALIVE`. O timeout padrão é 180 segundos e pode ser ajustado em `.env`.

Se o timeout ocorrer, o readiness script imprime a última resposta do master, o motivo observado e os logs recentes do master e workers. Valores inválidos de workers, porta ou timeout falham antes do polling.

`make status` mostra o estado dos serviços pelo Compose e consulta também a API do master: total de workers registrados, quantidade `ALIVE` e estado individual de cada worker. Se o master estiver indisponível ou houver menos workers ativos que o esperado, o comando retorna código diferente de zero com orientação de diagnóstico.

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

`make down` remove containers, rede e órfãos do projeto, mas preserva os volumes e imagens. É seguro executar após um `up` parcial, desde que o Compose project name usado seja o mesmo.

`make destroy` é a operação destrutiva e remove somente recursos Docker que carregam exatamente o label `io.github.brunolnetto.spark-duckdb-backend.project=<COMPOSE_PROJECT_NAME>`: containers, redes, volumes e imagens. Também remove diretórios gerados de build/runtime (`target`, `.bsp`, `.bloop`, `.metals`, `.sparkStaging`, `spark-warehouse` e `metastore_db`) dentro deste checkout. Não usa `docker system prune`, `docker volume prune` ou remoção global por nome/tag.

Por padrão, o comando exige digitar o nome do projeto para confirmar:

```bash
make destroy
```

Em automação ou após confirmação explícita, use:

```bash
FORCE=1 make destroy
make verify-clean
```

`destroy` preserva `.env` e todo o conteúdo de `reports/`. A remoção de uma rede ou volume em uso por recurso sem o label do projeto falha de forma conservadora, em vez de forçar a remoção desse recurso alheio.

`make verify-clean` falha se ainda existir container, rede, volume ou imagem com o label exato do projeto. Ele não faz limpeza por conta própria.
