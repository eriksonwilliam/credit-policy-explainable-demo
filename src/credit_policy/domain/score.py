"""Score simulado e reproduzível a partir de variáveis fictícias.

Todos os parâmetros abaixo são inventados para estudo: não derivam de dados
reais nem de modelo estatístico. A aritmética é inteira de ponta a ponta para
que as mesmas entradas produzam sempre o mesmo score, sem arredondamento.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum

PONTOS_BASE = 100
SCORE_MINIMO = 0
SCORE_MAXIMO = 1000


class ValidacaoError(ValueError):
    """Entradas ausentes, de tipo errado ou fora do intervalo permitido."""

    def __init__(self, problemas: tuple[str, ...]) -> None:
        self.problemas = problemas
        super().__init__("; ".join(problemas))


@dataclass(frozen=True)
class Faixa:
    """Intervalo fechado [minimo, maximo] de uma variável e os pontos que vale."""

    minimo: int
    maximo: int
    pontos: int
    descricao: str


@dataclass(frozen=True)
class Variavel:
    nome: str
    rotulo: str
    minimo: int
    maximo: int
    faixas: tuple[Faixa, ...]

    def pontuar(self, valor: int) -> Faixa:
        for faixa in self.faixas:
            if faixa.minimo <= valor <= faixa.maximo:
                return faixa
        raise ValidacaoError((f"{self.nome}: sem faixa para o valor {valor}",))


# Renda em centavos para seguir a regra de nunca usar float em dinheiro.
RENDA = Variavel(
    nome="renda_mensal_centavos",
    rotulo="Renda mensal fictícia",
    minimo=0,
    maximo=10_000_000,
    faixas=(
        Faixa(0, 199_999, 0, "abaixo de R$ 2.000,00"),
        Faixa(200_000, 499_999, 100, "de R$ 2.000,00 a R$ 4.999,99"),
        Faixa(500_000, 999_999, 180, "de R$ 5.000,00 a R$ 9.999,99"),
        Faixa(1_000_000, 10_000_000, 250, "a partir de R$ 10.000,00"),
    ),
)

COMPROMETIMENTO = Variavel(
    nome="comprometimento_percentual",
    rotulo="Comprometimento da renda",
    minimo=0,
    maximo=100,
    faixas=(
        Faixa(0, 30, 250, "até 30%"),
        Faixa(31, 50, 150, "de 31% a 50%"),
        Faixa(51, 70, 50, "de 51% a 70%"),
        Faixa(71, 100, 0, "acima de 70%"),
    ),
)

HISTORICO = Variavel(
    nome="atrasos_simulados_12_meses",
    rotulo="Histórico simulado de atrasos",
    minimo=0,
    maximo=12,
    faixas=(
        Faixa(0, 0, 250, "nenhum atraso"),
        Faixa(1, 1, 150, "1 atraso"),
        Faixa(2, 3, 50, "de 2 a 3 atrasos"),
        Faixa(4, 12, 0, "4 ou mais atrasos"),
    ),
)

RELACIONAMENTO = Variavel(
    nome="tempo_relacionamento_meses",
    rotulo="Tempo de relacionamento fictício",
    minimo=0,
    maximo=600,
    faixas=(
        Faixa(0, 11, 0, "menos de 12 meses"),
        Faixa(12, 35, 60, "de 12 a 35 meses"),
        Faixa(36, 59, 110, "de 36 a 59 meses"),
        Faixa(60, 600, 150, "a partir de 60 meses"),
    ),
)

VARIAVEIS: tuple[Variavel, ...] = (RENDA, COMPROMETIMENTO, HISTORICO, RELACIONAMENTO)


class FaixaScore(Enum):
    BAIXO = "baixo"
    MEDIO = "médio"
    BOM = "bom"
    EXCELENTE = "excelente"


# Limite inferior de cada faixa, da mais alta para a mais baixa; abaixo de
# todos os limites o score é BAIXO.
_LIMITES_FAIXA_SCORE: tuple[tuple[int, FaixaScore], ...] = (
    (800, FaixaScore.EXCELENTE),
    (600, FaixaScore.BOM),
    (400, FaixaScore.MEDIO),
)


def classificar(score: int) -> FaixaScore:
    if not SCORE_MINIMO <= score <= SCORE_MAXIMO:
        raise ValidacaoError((f"score fora do intervalo: {score}",))
    for limite_inferior, faixa in _LIMITES_FAIXA_SCORE:
        if score >= limite_inferior:
            return faixa
    return FaixaScore.BAIXO


@dataclass(frozen=True)
class PerfilFicticio:
    renda_mensal_centavos: int
    comprometimento_percentual: int
    atrasos_simulados_12_meses: int
    tempo_relacionamento_meses: int

    def __post_init__(self) -> None:
        problemas = tuple(
            problema
            for variavel in VARIAVEIS
            if (problema := _problema(variavel, getattr(self, variavel.nome)))
        )
        if problemas:
            raise ValidacaoError(problemas)

    @classmethod
    def de_entradas(cls, entradas: Mapping[str, object]) -> PerfilFicticio:
        """Constrói o perfil a partir de dados brutos, apontando todos os problemas."""
        problemas: list[str] = []
        valores: dict[str, int] = {}
        for variavel in VARIAVEIS:
            if variavel.nome not in entradas or entradas[variavel.nome] is None:
                problemas.append(f"{variavel.nome}: ausente")
                continue
            valor = entradas[variavel.nome]
            problema = _problema(variavel, valor)
            if problema:
                problemas.append(problema)
                continue
            assert isinstance(valor, int)
            valores[variavel.nome] = valor
        desconhecidas = sorted(set(entradas) - {variavel.nome for variavel in VARIAVEIS})
        problemas.extend(f"{nome}: variável desconhecida" for nome in desconhecidas)
        if problemas:
            raise ValidacaoError(tuple(problemas))
        return cls(**valores)


def _problema(variavel: Variavel, valor: object) -> str | None:
    # bool é subclasse de int em Python; True como renda seria aceito em silêncio.
    if isinstance(valor, bool) or not isinstance(valor, int):
        return f"{variavel.nome}: deve ser inteiro, recebido {type(valor).__name__}"
    if not variavel.minimo <= valor <= variavel.maximo:
        return f"{variavel.nome}: {valor} fora do intervalo [{variavel.minimo}, {variavel.maximo}]"
    return None


@dataclass(frozen=True)
class Contribuicao:
    variavel: str
    rotulo: str
    valor: int
    pontos: int
    faixa: str


@dataclass(frozen=True)
class ResultadoScore:
    score: int
    faixa: FaixaScore
    pontos_base: int
    contribuicoes: tuple[Contribuicao, ...]

    def __post_init__(self) -> None:
        soma = self.pontos_base + sum(c.pontos for c in self.contribuicoes)
        if soma != self.score:
            raise ValueError(f"contribuições somam {soma}, score é {self.score}")
        if classificar(self.score) is not self.faixa:
            raise ValueError(f"faixa {self.faixa.value} incompatível com {self.score}")

    def detalhar(self) -> str:
        itens = [
            ("Pontos base", f"{self.pontos_base:>5}"),
            *((f"{c.rotulo} ({c.faixa})", f"{c.pontos:>+5}") for c in self.contribuicoes),
            ("Score", f"{self.score:>5}  [{self.faixa.value}]"),
        ]
        largura = max(len(rotulo) for rotulo, _ in itens)
        return "\n".join(f"{rotulo:<{largura}}  {valor}" for rotulo, valor in itens)


def calcular_score(perfil: PerfilFicticio) -> ResultadoScore:
    contribuicoes = tuple(
        _contribuir(variavel, getattr(perfil, variavel.nome)) for variavel in VARIAVEIS
    )
    score = PONTOS_BASE + sum(c.pontos for c in contribuicoes)
    return ResultadoScore(
        score=score,
        faixa=classificar(score),
        pontos_base=PONTOS_BASE,
        contribuicoes=contribuicoes,
    )


def _contribuir(variavel: Variavel, valor: int) -> Contribuicao:
    faixa = variavel.pontuar(valor)
    return Contribuicao(
        variavel=variavel.nome,
        rotulo=variavel.rotulo,
        valor=valor,
        pontos=faixa.pontos,
        faixa=faixa.descricao,
    )
