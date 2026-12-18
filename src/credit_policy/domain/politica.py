"""Política simulada e versionada de aprovação, revisão e recusa.

As regras são dados, não funções arbitrárias: assim cada versão pode ser
comparada, registrada e reaplicada exatamente como era. Os limites da
POLITICA_V1 são fictícios e servem apenas para estudo.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

from credit_policy.domain.score import (
    FaixaScore,
    PerfilFicticio,
    ResultadoScore,
    ValidacaoError,
    calcular_score,
)


class ResultadoDecisao(Enum):
    APROVADO = "aprovado"
    REVISAO_MANUAL = "revisão manual"
    RECUSADO = "recusado"


# Quanto maior, mais restritivo: entre regras conflitantes vence a mais severa.
_SEVERIDADE = {
    ResultadoDecisao.APROVADO: 0,
    ResultadoDecisao.REVISAO_MANUAL: 1,
    ResultadoDecisao.RECUSADO: 2,
}


class PoliticaNaoEncontradaError(LookupError):
    """Versão de política inexistente no catálogo."""


class VersaoConflitanteError(ValueError):
    """Tentativa de registrar outro conteúdo sob uma versão já existente."""


@dataclass(frozen=True)
class RegraFaixaScore:
    codigo: str
    descricao: str
    resultado: ResultadoDecisao
    faixas: frozenset[FaixaScore]

    def aciona(self, perfil: PerfilFicticio, score: ResultadoScore) -> bool:
        return score.faixa in self.faixas


@dataclass(frozen=True)
class RegraComprometimentoAcima:
    codigo: str
    descricao: str
    resultado: ResultadoDecisao
    limite_percentual: int

    def aciona(self, perfil: PerfilFicticio, score: ResultadoScore) -> bool:
        return perfil.comprometimento_percentual > self.limite_percentual


# Conjunto fechado de tipos de regra: toda regra é um dado imutável e
# comparável, nunca uma função opaca.
type Regra = RegraFaixaScore | RegraComprometimentoAcima


@dataclass(frozen=True)
class RegraAcionada:
    """Cópia do que a regra dizia no momento da decisão."""

    codigo: str
    descricao: str
    resultado: ResultadoDecisao


@dataclass(frozen=True)
class Decisao:
    versao_politica: str
    resultado: ResultadoDecisao
    score: int
    faixa_score: FaixaScore
    regras_acionadas: tuple[RegraAcionada, ...]

    @property
    def regras_determinantes(self) -> tuple[RegraAcionada, ...]:
        """Regras acionadas que impõem o próprio resultado da decisão.

        Uma regra mais branda que também disparou (por exemplo, score alto numa
        recusa) não determina a recusa. A ordem é a das regras na política.
        """
        return tuple(r for r in self.regras_acionadas if r.resultado is self.resultado)

    @property
    def por_padrao(self) -> bool:
        """Verdadeiro quando nenhuma regra disparou e valeu o resultado padrão."""
        return not self.regras_acionadas


@dataclass(frozen=True)
class PoliticaVersao:
    versao: str
    regras: tuple[Regra, ...]
    resultado_padrao: ResultadoDecisao

    def __post_init__(self) -> None:
        problemas: list[str] = []
        if not self.versao.strip():
            problemas.append("versao: vazia")
        if not self.regras:
            problemas.append("regras: nenhuma regra definida")
        codigos = [regra.codigo for regra in self.regras]
        duplicados = sorted({codigo for codigo in codigos if codigos.count(codigo) > 1})
        problemas.extend(f"regras: código duplicado {codigo}" for codigo in duplicados)
        if problemas:
            raise ValidacaoError(tuple(problemas))

    def decidir(self, perfil: PerfilFicticio) -> Decisao:
        score = calcular_score(perfil)
        acionadas = tuple(
            RegraAcionada(regra.codigo, regra.descricao, regra.resultado)
            for regra in self.regras
            if regra.aciona(perfil, score)
        )
        resultado = max(
            (regra.resultado for regra in acionadas),
            key=_SEVERIDADE.__getitem__,
            default=self.resultado_padrao,
        )
        return Decisao(
            versao_politica=self.versao,
            resultado=resultado,
            score=score.score,
            faixa_score=score.faixa,
            regras_acionadas=acionadas,
        )


class CatalogoPoliticas:
    """Versões publicadas são imutáveis: decisões antigas sempre se reproduzem."""

    def __init__(self, politicas: Iterable[PoliticaVersao] = ()) -> None:
        self._por_versao: dict[str, PoliticaVersao] = {}
        for politica in politicas:
            self.registrar(politica)

    def registrar(self, politica: PoliticaVersao) -> None:
        existente = self._por_versao.get(politica.versao)
        if existente is not None and existente != politica:
            raise VersaoConflitanteError(
                f"versão {politica.versao} já registrada com outro conteúdo"
            )
        self._por_versao[politica.versao] = politica

    def obter(self, versao: str) -> PoliticaVersao:
        try:
            return self._por_versao[versao]
        except KeyError:
            raise PoliticaNaoEncontradaError(f"versão {versao} não encontrada") from None

    def versoes(self) -> tuple[str, ...]:
        return tuple(self._por_versao)

    def reproduzir(self, decisao: Decisao, perfil: PerfilFicticio) -> Decisao:
        """Reaplica a versão que gerou a decisão, ignorando versões mais novas."""
        return self.obter(decisao.versao_politica).decidir(perfil)


POLITICA_V1 = PoliticaVersao(
    versao="1.0.0",
    regras=(
        RegraFaixaScore(
            "REC-01",
            "score na faixa baixo",
            ResultadoDecisao.RECUSADO,
            frozenset({FaixaScore.BAIXO}),
        ),
        RegraComprometimentoAcima(
            "REC-02",
            "comprometimento acima de 70%",
            ResultadoDecisao.RECUSADO,
            70,
        ),
        RegraFaixaScore(
            "REV-01",
            "score na faixa médio",
            ResultadoDecisao.REVISAO_MANUAL,
            frozenset({FaixaScore.MEDIO}),
        ),
        RegraComprometimentoAcima(
            "REV-02",
            "comprometimento acima de 50%",
            ResultadoDecisao.REVISAO_MANUAL,
            50,
        ),
        RegraFaixaScore(
            "APR-01",
            "score na faixa bom ou excelente",
            ResultadoDecisao.APROVADO,
            frozenset({FaixaScore.BOM, FaixaScore.EXCELENTE}),
        ),
    ),
    resultado_padrao=ResultadoDecisao.REVISAO_MANUAL,
)
