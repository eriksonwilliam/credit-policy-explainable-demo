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

## Desenvolvimento

Requer Python 3.12.

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/ruff check src tests && .venv/bin/ruff format --check src tests
.venv/bin/mypy
.venv/bin/pytest   # falha abaixo de 100% de cobertura de linha e branch
```
