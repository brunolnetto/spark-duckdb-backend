# Progresso do projeto

## Estado atual

Fase 0 — reconhecimento e fundação, com build e infraestrutura local em construção. Este documento é o ponto de retomada para agentes e sessões futuras.

## Concluído

- Especificação técnica inicial registrada em [long-term-prompt.md](../long-term-prompt.md).
- Licença do repositório alinhada a Apache-2.0.
- Linha de base de versões registrada em [versions.env](../versions.env) e [versions.md](versions.md).
- README e estrutura inicial do repositório criados.
- Relações nativas de dependência e hierarquia do backlog registradas no GitHub.

## Em andamento

- #9 — spike de hooks do Spark, ColumnarRule, plugin, AQE e splits.
- #10 — spike de export Arrow do DuckDB para ColumnarBatch.
- #11 — build sbt, testes ScalaTest, scalafmt e assembly.
- #12 — imagens e cluster Docker Compose.

## Ainda não implementado ou comprovado

- Spikes ainda precisam ser executados em Spark 4.1.4 nos modos AQE on/off e em ambiente executor.
- Interoperabilidade Arrow 17 (usado nos testes de upstream DuckDB JDBC 2.0.1) com Arrow 18.3.0 (distribuído pelo Spark 4.1.4) ainda precisa ser medida; não presumir compatibilidade binária.
- Runtime DuckDB por executor e offload real.
- Testes diferenciais, integração, caos e infraestrutura.
- Benchmark reproduzível.

Nenhum comportamento de execução ou ganho de desempenho está confirmado neste estágio.

## Regra de atualização

Cada PR deve atualizar esta página quando alterar o estado de uma entrega relevante. Registre o que foi executado, os comandos exatos, o resultado observado e o que continua pendente. Não marque como concluído algo que apenas foi escrito ou inspecionado estaticamente.
