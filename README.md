# Política de Crédito Explicável — Demo

Demo educacional de política de crédito explicável com **dados fictícios**, criada para estudar score, regras de decisão e explicações sem avaliar pessoas ou conceder crédito real.

## Objetivo

Demonstrar como uma decisão simulada pode ser reproduzível, explicável em linguagem simples e auditável regra a regra.

## Escopo

- Score: cálculo simplificado a partir de variáveis fictícias.
- Política: regras de aprovação, revisão e recusa simuladas, versionadas.
- Explicação: motivos principais da decisão em linguagem clara.
- Simulação: cenários hipotéticos para comparar versões da política.
- Auditoria: registro de entradas fictícias, regras aplicadas e resultado.
- Posts: notas técnicas sobre explicabilidade e governança de regras.

## Fora de escopo

- Consulta a birôs, dados pessoais ou histórico financeiro real.
- Concessão, precificação ou recusa de crédito real.
- Uso de variáveis sensíveis ou discriminatórias.

## Dados

Todos os solicitantes, rendas, scores, dívidas e decisões usados neste repositório são fictícios e servem apenas para fins de estudo e portfólio.

## Como acompanhar

As issues organizam o trabalho por tema, com objetivo, escopo, fora de escopo e critérios de aceite.

## Score simulado

O módulo [`src/credit_policy/domain/score.py`](src/credit_policy/domain/score.py) calcula um score de 0 a 1000 a partir de quatro variáveis fictícias:

| Variável | Intervalo aceito | Pontos máximos |
| --- | --- | --- |
| `renda_mensal_centavos` | 0 a 10.000.000 (R$ 100.000,00) | 250 |
| `comprometimento_percentual` | 0 a 100 | 250 |
| `atrasos_simulados_12_meses` | 0 a 12 | 250 |
| `tempo_relacionamento_meses` | 0 a 600 | 150 |

O score é a soma de 100 pontos base com a contribuição de cada variável, definida por faixas fixas. Toda a aritmética é inteira, então as mesmas entradas geram sempre o mesmo resultado, e o próprio resultado verifica que as contribuições somam o score. As faixas de score são: baixo (0–399), médio (400–599), bom (600–799) e excelente (800–1000).

Entradas ausentes, de tipo errado, fora do intervalo ou desconhecidas são rejeitadas com `ValidacaoError`, que lista todos os problemas de uma vez.

Os pesos e as faixas são inventados para estudo e não representam nenhum modelo real.

## Política simulada

O módulo [`src/credit_policy/domain/politica.py`](src/credit_policy/domain/politica.py) aplica regras versionadas sobre o score e o comprometimento fictícios e devolve um de três resultados simulados: aprovado, revisão manual ou recusado.

A versão `1.0.0` tem estas regras, todas fictícias:

| Código | Condição | Resultado |
| --- | --- | --- |
| `REC-01` | score na faixa baixo | recusado |
| `REC-02` | comprometimento acima de 70% | recusado |
| `REV-01` | score na faixa médio | revisão manual |
| `REV-02` | comprometimento acima de 50% | revisão manual |
| `APR-01` | score na faixa bom ou excelente | aprovado |

Todas as regras são avaliadas e prevalece a mais restritiva entre as acionadas (recusado > revisão manual > aprovado). Se nenhuma disparar, vale o resultado padrão declarado na versão. Cada decisão registra a versão da política, o score, a faixa e uma cópia das regras acionadas.

Versões publicadas são imutáveis: o catálogo recusa outro conteúdo sob um número de versão já registrado, então reaplicar a versão de uma decisão antiga reproduz exatamente o mesmo resultado, mesmo depois que versões novas entram.

## Explicação

O módulo [`src/credit_policy/domain/explicacao.py`](src/credit_policy/domain/explicacao.py) traduz uma decisão simulada em até três motivos em linguagem clara, com uma orientação genérica sobre o que mudaria o cenário hipotético.

- Os motivos vêm só das regras acionadas que determinaram o resultado, na ordem da política. Uma regra mais branda que também disparou, como score alto numa recusa, não vira motivo.
- Os textos ficam num catálogo por versão da política e não citam limites, pontos nem variáveis sensíveis.
- Nenhum texto promete aprovação futura nem dá aconselhamento financeiro.

Exemplos com perfis fictícios e a política `1.0.0`:

**Aprovado**: renda de R$ 6.500,00, comprometimento de 25%, nenhum atraso e 48 meses de relacionamento.

```text
A simulação resultou em aprovação.

Motivos principais:
- A pontuação simulada ficou numa faixa alta, sem outro fator que pedisse cautela.

Política 1.0.0. Resultado simulado com dados fictícios. Não é uma decisão de crédito real.
```

**Revisão manual**: renda de R$ 2.500,00, comprometimento de 40%, 1 atraso e 12 meses de relacionamento.

```text
A simulação indicou que o caso precisa de revisão manual.

Motivos principais:
- A pontuação simulada ficou numa faixa intermediária.

O que mudaria o cenário hipotético:
- Um histórico simulado sem atrasos e um relacionamento mais longo tendem a elevar a pontuação.

Política 1.0.0. Resultado simulado com dados fictícios. Não é uma decisão de crédito real.
```

**Recusado**: renda de R$ 1.500,00, comprometimento de 80%, 5 atrasos e 3 meses de relacionamento.

```text
A simulação resultou em recusa.

Motivos principais:
- A pontuação simulada ficou na faixa mais baixa.
- Uma parte muito grande da renda fictícia já está comprometida com dívidas.

O que mudaria o cenário hipotético:
- Um histórico simulado sem atrasos e um relacionamento mais longo tendem a elevar a pontuação.
- Reduzir a parte da renda comprometida com dívidas tende a melhorar o cenário.

Política 1.0.0. Resultado simulado com dados fictícios. Não é uma decisão de crédito real.
```

## Simulação

O módulo [`src/credit_policy/domain/simulacao.py`](src/credit_policy/domain/simulacao.py) compara versões da política sobre uma carteira sintética antes de adotar qualquer mudança.

- `gerar_carteira(semente, tamanho)` cria perfis com um gerador de semente própria. A mesma semente gera sempre a mesma carteira. Para cada variável, sorteia primeiro uma faixa e depois um valor dentro dela, para que todas as faixas apareçam.
- Os perfis têm só um identificador sequencial (`FICT-0001`, …) e as quatro variáveis fictícias do score. Não há nome, documento nem qualquer atributo de pessoa real.
- `comparar(carteira, base, candidata)` resume as diferenças em tabelas: distribuição por resultado, por faixa de score e resultado, por motivo principal (a primeira regra determinante) e as mudanças de resultado perfil a perfil.

Exemplo: semente `2026`, 1.000 perfis, comparando a `1.0.0` com uma candidata fictícia que só sobe o limite da `REV-02` de 50% para 60%.

<!-- exemplo-simulacao:inicio -->
Carteira sintética com 1000 perfis fictícios.

| Resultado | 1.0.0 | 1.1.0-candidata | Diferença |
| --- | ---: | ---: | ---: |
| aprovado | 284 (28,4%) | 302 (30,2%) | +18 |
| revisão manual | 361 (36,1%) | 343 (34,3%) | -18 |
| recusado | 355 (35,5%) | 355 (35,5%) | +0 |

| Faixa de score / resultado | 1.0.0 | 1.1.0-candidata | Diferença |
| --- | ---: | ---: | ---: |
| baixo / recusado | 216 (21,6%) | 216 (21,6%) | +0 |
| médio / revisão manual | 311 (31,1%) | 311 (31,1%) | +0 |
| médio / recusado | 104 (10,4%) | 104 (10,4%) | +0 |
| bom / aprovado | 208 (20,8%) | 226 (22,6%) | +18 |
| bom / revisão manual | 50 (5,0%) | 32 (3,2%) | -18 |
| bom / recusado | 35 (3,5%) | 35 (3,5%) | +0 |
| excelente / aprovado | 76 (7,6%) | 76 (7,6%) | +0 |

| Motivo principal | 1.0.0 | 1.1.0-candidata | Diferença |
| --- | ---: | ---: | ---: |
| APR-01 | 284 (28,4%) | 302 (30,2%) | +18 |
| REC-01 | 216 (21,6%) | 216 (21,6%) | +0 |
| REC-02 | 139 (13,9%) | 139 (13,9%) | +0 |
| REV-01 | 311 (31,1%) | 311 (31,1%) | +0 |
| REV-02 | 50 (5,0%) | 32 (3,2%) | -18 |

| Mudança de resultado | Perfis |
| --- | ---: |
| revisão manual → aprovado | 18 |
| total alterado | 18 (1,8%) |
<!-- exemplo-simulacao:fim -->

## Auditoria

Cada decisão simulada pode ser registrada numa trilha que serve para revisão posterior sem depender do estado atual da política.

- [`domain/auditoria.py`](src/credit_policy/domain/auditoria.py): `RegistroAuditoria` é uma cópia completa do que foi decidido e exibido: entradas fictícias, score, faixa, versão da política, regras acionadas, resultado, motivos exibidos e carimbo de tempo em UTC. Ele é serializado como uma linha JSON, que é o log da demo.
- [`application/auditoria.py`](src/credit_policy/application/auditoria.py): `ServicoAuditoria` registra uma decisão, consulta o histórico por identificador fictício e reexecuta um registro com a versão gravada nele, apontando divergências campo a campo.
- [`application/ports.py`](src/credit_policy/application/ports.py): portas `Relogio` e `RepositorioAuditoria`. A demo usa os adapters de [`infrastructure/memoria.py`](src/credit_policy/infrastructure/memoria.py): uma trilha em memória, que só acrescenta registros, e o relógio do sistema em UTC.

Garantias:

- Reexecutar um registro, inclusive restaurado a partir da linha de log, reproduz o mesmo score, resultado, regras e motivos.
- Versões novas da política não mudam registros antigos: o registro guarda a versão, e o catálogo recusa outro conteúdo sob uma versão já publicada.
- O identificador precisa seguir o padrão sintético `FICT-<número>`, e o log só contém as variáveis fictícias do score, sem nome, documento ou variável sensível.

Exemplo de linha de log:

```json
{"entradas": {"atrasos_simulados_12_meses": 1, "comprometimento_percentual": 40, "renda_mensal_centavos": 250000, "tempo_relacionamento_meses": 12}, "faixa_score": "médio", "identificador": "FICT-0001", "momento": "2026-01-15T12:00:00Z", "motivos": ["A pontuação simulada ficou numa faixa intermediária."], "regras_acionadas": [{"codigo": "REV-01", "descricao": "score na faixa médio", "resultado": "revisão manual"}], "resultado": "revisão manual", "score": 560, "versao_politica": "1.0.0"}
```

## Posts

Notas técnicas curtas, com exemplos só de perfis fictícios e as limitações de cada peça:

- [Score simplificado: o que ele mostra e o que ele esconde](docs/posts/01-score-simplificado.md) (#1)
- [Motivos de decisão em linguagem clara](docs/posts/02-motivos-em-linguagem-clara.md) (#3)
- [Simulação de políticas com carteira fictícia](docs/posts/03-simulacao-com-carteira-ficticia.md) (#4)

## Desenvolvimento

Requer Python 3.12.

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/ruff check src tests && .venv/bin/ruff format --check src tests
.venv/bin/mypy
.venv/bin/pytest   # falha abaixo de 100% de cobertura de linha e branch
```
