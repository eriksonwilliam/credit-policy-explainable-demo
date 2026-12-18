# Score simplificado: o que ele mostra e o que ele esconde

> Nota técnica educacional. Todos os perfis, valores e pesos são fictícios. Nada aqui é modelo de crédito real, recomendação de crédito ou aconselhamento financeiro.

- Issue: [#1 Score: cálculo simplificado com variáveis fictícias](https://github.com/eriksonwilliam/credit-policy-explainable-demo/issues/1)
- Código: [`src/credit_policy/domain/score.py`](../../src/credit_policy/domain/score.py)
- Testes: [`tests/test_score.py`](../../tests/test_score.py)

## A ideia

O score da demo vale de 0 a 1000 e é uma soma: 100 pontos base mais a contribuição de quatro variáveis fictícias (renda mensal, comprometimento da renda, atrasos simulados em 12 meses e tempo de relacionamento). Cada variável é dividida em faixas fixas, e cada faixa vale um número de pontos.

Somar pontos por faixa é a forma mais simples de deixar o resultado explicável: dá para ver de onde veio cada ponto. Para um perfil fictício com renda de R$ 6.500,00, 25% de comprometimento, nenhum atraso e 48 meses de relacionamento, a saída de `detalhar()` é:

```text
Pontos base                                             100
Renda mensal fictícia (de R$ 5.000,00 a R$ 9.999,99)   +180
Comprometimento da renda (até 30%)                     +250
Histórico simulado de atrasos (nenhum atraso)          +250
Tempo de relacionamento fictício (de 36 a 59 meses)    +110
Score                                                   890  [excelente]
```

## Três decisões de implementação

**Aritmética inteira.** A renda está em centavos e todos os pontos são inteiros. Não existe arredondamento, então as mesmas entradas dão sempre o mesmo score, em qualquer máquina.

**A soma é verificada, não presumida.** O objeto de resultado se recusa a existir se a soma das contribuições não bater com o score. Os testes percorrem todas as 4.096 combinações de valores de fronteira das faixas e conferem essa soma, os limites de 0 a 1000 e a monotonicidade: mais renda nunca reduz o score, mais atraso nunca o aumenta.

**Validação de uma vez só.** Campos ausentes, tipos errados (inclusive `True` no lugar de um número), valores fora do intervalo e variáveis desconhecidas são reunidos num único erro. Quem chama vê todos os problemas, não só o primeiro.

## Limitações

Um score assim é bom para estudar explicabilidade e ruim para quase todo o resto.

- **Os pesos são inventados.** Nenhum número foi calibrado contra dados de inadimplência. Um score de 890 não significa uma probabilidade de pagamento; significa só que o perfil caiu nas faixas que valem mais pontos.
- **Faixas criam degraus.** Com 40% de comprometimento, 1 atraso e 12 meses de relacionamento, uma renda de R$ 4.999,99 dá 560 pontos e revisão manual, enquanto R$ 5.000,00 dá 640 pontos e aprovação. Um centavo muda a decisão. Isso é fácil de explicar e difícil de defender.
- **Não há interação entre variáveis.** Na soma, comprometimento alto pesa igual para qualquer renda. Na prática, os efeitos se combinam.
- **Variável não sensível ainda pode ser proxy.** A demo não usa idade, gênero, raça, endereço nem nada parecido. Mesmo assim, renda e tempo de relacionamento podem se correlacionar com atributos protegidos numa população real. Excluir a variável sensível não basta; um modelo real precisaria medir esse efeito.
- **Monotonicidade foi imposta, não aprendida.** Ela torna o resultado previsível, mas é uma premissa da demo, não uma descoberta.

## Para que serve

Para ter uma base em que cada ponto é rastreável e testável. As próximas peças da demo (política, explicação, simulação e auditoria) dependem disso: só dá para explicar e auditar uma decisão se o número de que ela partiu for reproduzível.
