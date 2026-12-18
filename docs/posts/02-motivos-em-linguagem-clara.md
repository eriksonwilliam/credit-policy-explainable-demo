# Motivos de decisão em linguagem clara

> Nota técnica educacional. Todos os perfis, regras e textos são fictícios. Nada aqui é comunicação real com solicitantes, promessa de aprovação ou aconselhamento financeiro.

- Issue: [#3 Explicação: motivos da decisão em linguagem clara](https://github.com/eriksonwilliam/credit-policy-explainable-demo/issues/3)
- Código: [`src/credit_policy/domain/explicacao.py`](../../src/credit_policy/domain/explicacao.py)
- Testes: [`tests/test_explicacao.py`](../../tests/test_explicacao.py)

## O problema

A política da demo avalia todas as regras e fica com a mais restritiva. Isso quer dizer que várias regras podem disparar ao mesmo tempo, inclusive regras que apontam em direções opostas. Listar todas como "motivos" confunde mais do que explica.

Um perfil fictício com renda de R$ 10.000,00, 75% de comprometimento, nenhum atraso e 60 meses de relacionamento faz 750 pontos, na faixa bom. Três regras disparam:

- `REC-02`: comprometimento acima de 70%, que recusa;
- `REV-02`: comprometimento acima de 50%, que manda para revisão;
- `APR-01`: score bom ou excelente, que aprova.

O resultado é recusa. Dizer que "a pontuação ficou numa faixa alta" é um dos motivos de uma recusa seria verdade sobre a regra e mentira sobre a decisão.

## A escolha: só as regras determinantes

Motivo é a regra que disparou **e** impõe o mesmo resultado da decisão. Regras mais brandas ficam de fora. A ordem é a das regras na política, e o limite é de três motivos. Para o perfil acima, a explicação inteira é:

```text
A simulação resultou em recusa.

Motivos principais:
- Uma parte muito grande da renda fictícia já está comprometida com dívidas.

O que mudaria o cenário hipotético:
- Reduzir a parte da renda comprometida com dívidas tende a melhorar o cenário.

Política 1.0.0. Resultado simulado com dados fictícios. Não é uma decisão de crédito real.
```

Os testes conferem isso em toda a grade de perfis: cada motivo exibido corresponde a uma regra que de fato disparou e que determinou o resultado.

## Texto separado da regra, mas versionado com ela

Os textos não ficam dentro das regras. Eles vivem num catálogo indexado pela versão da política e pelo código da regra. A política continua sendo só lógica, e o texto ganha o mesmo controle de versão: uma decisão da versão `1.0.0` é explicada com os textos da `1.0.0`. Se faltar texto para uma regra que determinou o resultado, a explicação falha com um erro tipado em vez de mostrar algo genérico.

## O que os textos não dizem

- **Nenhum número.** Os textos dizem "uma parte muito grande da renda", não "acima de 70%". Um teste falha se qualquer texto tiver um dígito. A explicação diz o que pesou, não como a regra foi calibrada.
- **Nenhuma variável sensível.** Um teste procura termos como idade, gênero, raça, religião, CEP e endereço em todos os textos.
- **Nenhuma promessa.** "Tende a melhorar o cenário" em vez de "você será aprovado". Um teste procura expressões de garantia.

## Limitações

- **Esconder o limite é uma escolha, não uma regra universal.** Não mostrar o número evita expor a calibragem e incentivar ajuste fino só para passar no corte, mas também tira de quem lê uma informação útil. Em um contexto real, essa troca precisaria ser decidida com base em regulação e em quem lê.
- **Os testes de texto são listas de palavras.** Eles pegam o óbvio, não o sentido. Um texto pode evitar todas as palavras proibidas e ainda assim insinuar algo inadequado; revisão humana continua necessária.
- **A orientação é genérica de propósito.** Ela descreve a direção que melhora um cenário hipotético, não uma recomendação para alguém.
- **Precedência por severidade é simples.** Entre regras do mesmo resultado, a ordem da política decide qual aparece primeiro. Não há medida de quanto cada uma contribuiu.
