# Simulação de políticas com carteira fictícia

> Nota técnica educacional. A carteira é sintética e os perfis são fictícios, sem correspondência com pessoas reais. Nada aqui é previsão de inadimplência, precificação ou recomendação de crédito.

- Issue: [#4 Simulação: cenários hipotéticos e comparação de políticas](https://github.com/eriksonwilliam/credit-policy-explainable-demo/issues/4)
- Código: [`src/credit_policy/domain/simulacao.py`](../../src/credit_policy/domain/simulacao.py)
- Testes: [`tests/test_simulacao.py`](../../tests/test_simulacao.py)

## Por que simular antes de mudar

Mudar uma regra da política parece local: sobe um limite aqui, desce uma faixa ali. O efeito, porém, aparece na carteira inteira, e só olhando para ela dá para confirmar que caiu onde se esperava. A demo trata toda mudança como uma versão candidata e a compara com a versão atual sobre a mesma carteira antes de adotá-la.

## Carteira sintética e reproduzível

`gerar_carteira(semente, tamanho)` usa um gerador de números aleatórios com semente própria, sem tocar no gerador global do Python. A mesma semente gera sempre a mesma carteira, e uma carteira menor é prefixo de uma maior com a mesma semente. Os perfis têm só um identificador sequencial (`FICT-0001`, …) e as quatro variáveis fictícias do score.

Para cada variável, o gerador sorteia primeiro uma faixa e depois um valor dentro dela. Sem isso, a renda, que vai até R$ 100.000,00, cairia quase sempre na faixa mais alta, e as faixas baixas, justamente as que mais interessam numa política, quase não apareceriam.

## Um exemplo

Semente `2026`, 1.000 perfis. A candidata `1.1.0-candidata` é igual à `1.0.0`, exceto que a regra `REV-02` manda para revisão manual a partir de 60% de comprometimento, e não mais de 50%.

| Resultado | 1.0.0 | 1.1.0-candidata | Diferença |
| --- | ---: | ---: | ---: |
| aprovado | 284 (28,4%) | 302 (30,2%) | +18 |
| revisão manual | 361 (36,1%) | 343 (34,3%) | -18 |
| recusado | 355 (35,5%) | 355 (35,5%) | +0 |

| Mudança de resultado | Perfis |
| --- | ---: |
| revisão manual → aprovado | 18 |
| total alterado | 18 (1,8%) |

A tabela completa no [README](../../README.md#simulação) também mostra o efeito por faixa de score e por motivo principal: as 18 mudanças saem todas da faixa bom e do motivo `REV-02`. É o que se esperaria da mudança, e ver isso confirmado é o objetivo do exercício.

## Invariantes que os testes cobram

- Cada decisão é contada exatamente uma vez em cada distribuição (por resultado, por faixa e por motivo).
- A variação de cada resultado entre as versões é igual às entradas menos as saídas na tabela de mudanças. Se a tabela de resultados disser +18 em aprovado, as mudanças precisam explicar esses 18.
- Duas versões com as mesmas regras não alteram nenhum perfil.
- Os percentuais são calculados só com inteiros, com uma casa e arredondamento de metade para cima, então a tabela é idêntica em qualquer máquina.

## Limitações

- **A distribuição da carteira é arbitrária.** Sortear faixas de modo uniforme garante cobertura, mas não se parece com nenhuma população. Os números absolutos (28,4% de aprovação) não dizem nada sobre o mundo; com as sementes 1, 2 e 3, a aprovação da mesma política fica em 268, 293 e 272 perfis em 1.000. Só a comparação entre versões sobre a mesma carteira tem leitura.
- **As variáveis são sorteadas de forma independente.** Na realidade, renda, comprometimento e histórico se relacionam. A carteira contém combinações que seriam raras ou impossíveis.
- **Não há desfecho.** A simulação mostra quantas decisões mudam, não se a mudança foi boa. Sem saber quem pagaria ou não, e não existe isso numa carteira fictícia, não dá para dizer que uma versão é melhor; só que ela é diferente, e onde.
- **Não há análise por grupo.** A demo não tem atributos de grupo, de propósito. Uma avaliação real de impacto precisaria medir se a mudança afeta grupos de forma desigual, o que exige dados e cuidados que estão fora do escopo.
