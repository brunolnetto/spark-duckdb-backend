# Progresso do projeto

## Estado atual

Fase 0 — reconhecimento e fundação. Este documento é o ponto de retomada para agentes e sessões futuras.

## Concluído

- Especificação técnica inicial registrada em [long-term-prompt.md](../long-term-prompt.md).
- Licença do repositório alinhada a Apache-2.0.
- Relações nativas de dependência e hierarquia do backlog registradas no GitHub.

## Em andamento

- #7 — verificar e fixar versões, coordenadas Maven e imagens-base.
- #8 — criar o esqueleto e a documentação inicial do repositório.

## Ainda não implementado

- Spikes dos hooks do Spark e do export Arrow.
- Build sbt e assembly da extensão.
- Imagens e cluster Docker Compose.
- Runtime DuckDB nos executores e offload.
- Testes diferenciais, integração, caos e infraestrutura.
- Benchmark reproduzível.

Nenhum comportamento de execução ou ganho de desempenho está confirmado neste estágio.

## Regra de atualização

Cada PR deve atualizar esta página quando alterar o estado de uma entrega relevante. Registre o que foi executado, os comandos exatos, o resultado observado e o que continua pendente. Não marque como concluído algo que apenas foi escrito ou inspecionado estaticamente.
