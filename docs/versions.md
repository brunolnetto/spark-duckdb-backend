# Versões e proveniência

Registro das versões verificadas para a linha de base do projeto. As versões centrais ficam em `versions.env`; este documento registra a justificativa e as fontes para revisão.

## Matriz fixada

| Componente | Versão | Evidência / decisão |
|---|---:|---|
| Apache Spark | `4.1.4` | Release oficial da linha 4.1; selecionada intencionalmente para manter a comparação planejada com Gluten/Velox na mesma linha. Não atualizar para 4.2/4.3 sem revisar esse requisito. |
| Scala binary | `2.13` | Spark 4 requer Scala 2.13. |
| Scala | `2.13.17` | Declarada no POM da tag Spark `v4.1.4`. |
| Java | `17` | Declarado como `java.version` no POM Spark `v4.1.4`; também suportado pela documentação de build. |
| Apache Arrow | `18.3.0` | Declarada como `arrow.version` no POM Spark `v4.1.4`. |
| DuckDB JDBC | `2.0.1.0` | Coordenada Maven publicada na documentação oficial DuckDB 2.0.1. |
| Spark distribution | `4.1.4-bin-hadoop3` | Artefato binário oficial; usar verificação SHA-512 e assinatura PGP durante o build da imagem. |

## Imagens base

As imagens de build e runtime são bases Eclipse Temurin 17, com tags e OCI index digests fixados em `versions.env`:

- Build: `eclipse-temurin:17-jdk-jammy@sha256:96ac8197b2cbc2bb0f9fbcbf91dbb0015f43b3c76a1cb351892da12e7bb91bed`
- Runtime: `eclipse-temurin:17-jre-jammy@sha256:c6a5dd70fb24f4e07ef88cbda8efb613a5a649a1af071a41de8eaabd1ee6b5da`

Os valores são os digests de índice multi-plataforma, não digests de manifesto de uma arquitetura específica. Isso permite que Docker selecione a variante da plataforma sob o mesmo índice. Antes de publicar ou atualizar imagens, inspecione novamente os manifests para `linux/amd64` e `linux/arm64`; a atualização de digest deve ser deliberada e revisada.

Não foi adotada uma imagem pronta `apache/spark` nesta linha de base: a tag multi-arquitetura correspondente a Spark 4.1.4 não foi confirmada nas fontes consultadas. A imagem do projeto deve ser construída sobre as bases Temurin fixadas, instalando o artefato oficial Spark 4.1.4. Não substitua isso por uma imagem 4.1.3 ou por uma tag flutuante.

## Compatibilidade e limites conhecidos

- Spark 4.1.4 usa Scala 2.13; por isso o artefato é `spark-sql_2.13`, não o artefato binário Scala 2.12.
- As dependências Arrow já fornecidas pelo Spark devem usar exatamente `18.3.0` e escopo `provided` no projeto sbt. O empacotamento de módulos ausentes, em especial `arrow-c-data`, depende da evidência do spike de export Arrow (#10); esta pinagem não presume que o módulo já esteja no classpath.
- DuckDB JDBC 2.0.1.0 é fixado como versão inicial. A interoperabilidade real entre o export Arrow do driver e Arrow 18.3.0 ainda precisa ser provada no spike #10 e nos testes do iterador (#21).
- A seleção de Java 17 é o baseline conservador requerido pela própria árvore de build do Spark 4.1.4. Java 21 não é adotado neste primeiro baseline.

## Fontes primárias

1. [Spark 4.1.4 release notes](https://spark.apache.org/releases/spark-release-4-1-4.html)
2. [Spark 4.1.4 POM — tag oficial](https://github.com/apache/spark/blob/v4.1.4/pom.xml) — `java.version=17`, `scala.version=2.13.17`, `arrow.version=18.3.0`.
3. [Spark 4.1.4 quick start](https://spark.apache.org/docs/4.1.4/quick-start.html) — dependência `spark-sql_2.13:4.1.4`.
4. [Spark 4.1.4 building guide](https://spark.apache.org/docs/4.1.4/building-spark.html) — Java 17/21 e Scala 2.13.
5. [DuckDB 2.0.1 installation guide](https://duckdb.org/docs/2.0/installation) — coordenada `org.duckdb:duckdb_jdbc:2.0.1.0` e SHA-256 do JAR `3f55cea5cac918c8b4f0519be019f2323fffbdc482dfcd5f73f54189ba9ad5ce`.
6. [Apache Spark 4.1.4 binary distribution](https://downloads.apache.org/spark/spark-4.1.4/) — tarball, checksum SHA-512 e assinatura PGP.
7. [Temurin 17 JDK Jammy image](https://hub.docker.com/layers/library/eclipse-temurin/17-jdk-jammy/images/sha256-7cdcea11fe0f6ac294cc0a31e925822997ec2041260205206a4d3837b089197c) — OCI index digest usado para build.
8. [Temurin 17 JRE Jammy image](https://hub.docker.com/layers/library/eclipse-temurin/17-jre-jammy) — OCI index digest usado para runtime.

## Validação ainda pendente

Esta issue confirma a existência e fixa coordenadas/fontes. Ela não afirma que a extensão já compila ou que os buffers Arrow do DuckDB são intercambiáveis com os do Spark. Essas propriedades são verificadas nos spikes #9/#10 e no build #11. O build das imagens deverá validar checksum e assinatura do tarball, além de testar ambas as arquiteturas suportadas.
