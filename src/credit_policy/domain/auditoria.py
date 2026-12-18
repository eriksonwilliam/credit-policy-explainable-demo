"""Registro de auditoria de uma decisão simulada.

O registro é uma cópia completa do que foi decidido e exibido, não uma
referência à política: ele continua legível e verificável mesmo que versões
novas entrem depois. A forma serializada (uma linha JSON) é o log da demo e
contém só o identificador sintético e as variáveis fictícias do score.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from credit_policy.domain.explicacao import Explicacao
from credit_policy.domain.politica import Decisao, RegraAcionada, ResultadoDecisao
from credit_policy.domain.score import VARIAVEIS, FaixaScore, PerfilFicticio, ValidacaoError

PADRAO_IDENTIFICADOR = re.compile(r"FICT-\d{1,9}")

CHAVES_DO_REGISTRO = frozenset(
    {
        "identificador",
        "momento",
        "versao_politica",
        "entradas",
        "score",
        "faixa_score",
        "resultado",
        "regras_acionadas",
        "motivos",
    }
)


@dataclass(frozen=True)
class RegistroAuditoria:
    identificador: str
    momento: datetime
    versao_politica: str
    entradas: PerfilFicticio
    score: int
    faixa_score: FaixaScore
    resultado: ResultadoDecisao
    regras_acionadas: tuple[RegraAcionada, ...]
    motivos: tuple[str, ...]

    def __post_init__(self) -> None:
        problemas = []
        if not PADRAO_IDENTIFICADOR.fullmatch(self.identificador):
            problemas.append(
                f"identificador: {self.identificador!r} não segue o padrão sintético FICT-<número>"
            )
        if self.momento.utcoffset() != UTC.utcoffset(None):
            problemas.append("momento: precisa estar em UTC")
        if problemas:
            raise ValidacaoError(tuple(problemas))

    def para_json(self) -> str:
        dados = {
            "identificador": self.identificador,
            "momento": self.momento.isoformat().replace("+00:00", "Z"),
            "versao_politica": self.versao_politica,
            "entradas": {v.nome: getattr(self.entradas, v.nome) for v in VARIAVEIS},
            "score": self.score,
            "faixa_score": self.faixa_score.value,
            "resultado": self.resultado.value,
            "regras_acionadas": [
                {"codigo": r.codigo, "descricao": r.descricao, "resultado": r.resultado.value}
                for r in self.regras_acionadas
            ],
            "motivos": list(self.motivos),
        }
        return json.dumps(dados, ensure_ascii=False, sort_keys=True)

    @classmethod
    def de_json(cls, linha: str) -> RegistroAuditoria:
        try:
            dados = json.loads(linha)
            if not isinstance(dados, dict) or set(dados) != CHAVES_DO_REGISTRO:
                raise ValidacaoError(("registro: chaves diferentes das esperadas",))
            return cls(
                identificador=dados["identificador"],
                momento=datetime.fromisoformat(dados["momento"]),
                versao_politica=dados["versao_politica"],
                entradas=PerfilFicticio.de_entradas(dados["entradas"]),
                score=dados["score"],
                faixa_score=FaixaScore(dados["faixa_score"]),
                resultado=ResultadoDecisao(dados["resultado"]),
                regras_acionadas=tuple(_regra(r) for r in dados["regras_acionadas"]),
                motivos=tuple(dados["motivos"]),
            )
        except ValidacaoError:
            raise
        except (ValueError, TypeError, KeyError, AttributeError) as erro:
            raise ValidacaoError((f"registro: ilegível ({erro})",)) from erro


def _regra(dados: Any) -> RegraAcionada:
    return RegraAcionada(dados["codigo"], dados["descricao"], ResultadoDecisao(dados["resultado"]))


def criar_registro(
    identificador: str,
    perfil: PerfilFicticio,
    decisao: Decisao,
    explicacao: Explicacao,
    momento: datetime,
) -> RegistroAuditoria:
    return RegistroAuditoria(
        identificador=identificador,
        momento=momento,
        versao_politica=decisao.versao_politica,
        entradas=perfil,
        score=decisao.score,
        faixa_score=decisao.faixa_score,
        resultado=decisao.resultado,
        regras_acionadas=decisao.regras_acionadas,
        motivos=tuple(motivo.texto for motivo in explicacao.motivos),
    )


def divergencias(original: RegistroAuditoria, reexecutado: RegistroAuditoria) -> tuple[str, ...]:
    """Campos calculados que mudaram na reexecução.

    Identificador, momento, versão e entradas não entram: a reexecução parte
    justamente deles.
    """
    campos = ("score", "faixa_score", "resultado")
    encontradas = [
        f"{campo}: registrado {getattr(original, campo)!r}, "
        f"reexecutado {getattr(reexecutado, campo)!r}"
        for campo in campos
        if getattr(original, campo) != getattr(reexecutado, campo)
    ]
    if original.regras_acionadas != reexecutado.regras_acionadas:
        encontradas.append("regras_acionadas: diferentes das registradas")
    if original.motivos != reexecutado.motivos:
        encontradas.append("motivos: diferentes dos registrados")
    return tuple(encontradas)
