"""Motivos da decisão simulada em linguagem clara.

Os textos ficam num catálogo por versão da política, e não dentro das regras,
para que a política permaneça só lógica e a linguagem também seja versionada.
Nenhum texto cita limites ou pontos: a explicação diz o que pesou, não como a
regra foi calibrada.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from credit_policy.domain.politica import Decisao, ResultadoDecisao

MAXIMO_MOTIVOS = 3

AVISO = "Resultado simulado com dados fictícios. Não é uma decisão de crédito real."

_RESUMOS = {
    ResultadoDecisao.APROVADO: "A simulação resultou em aprovação.",
    ResultadoDecisao.REVISAO_MANUAL: "A simulação indicou que o caso precisa de revisão manual.",
    ResultadoDecisao.RECUSADO: "A simulação resultou em recusa.",
}

MOTIVO_PADRAO = (
    "Nenhuma regra específica se aplicou ao perfil, então valeu o resultado padrão "
    "desta versão da política."
)


class TextoNaoEncontradoError(LookupError):
    """Versão da política ou regra sem texto de explicação."""


@dataclass(frozen=True)
class TextoRegra:
    motivo: str
    orientacao: str | None


@dataclass(frozen=True)
class Motivo:
    codigo_regra: str | None
    texto: str


@dataclass(frozen=True)
class Explicacao:
    versao_politica: str
    resultado: ResultadoDecisao
    resumo: str
    motivos: tuple[Motivo, ...]
    orientacoes: tuple[str, ...]
    aviso: str = AVISO

    def formatar(self) -> str:
        linhas = [self.resumo, "", "Motivos principais:"]
        linhas.extend(f"- {motivo.texto}" for motivo in self.motivos)
        if self.orientacoes:
            linhas.extend(["", "O que mudaria o cenário hipotético:"])
            linhas.extend(f"- {orientacao}" for orientacao in self.orientacoes)
        linhas.extend(["", f"Política {self.versao_politica}. {self.aviso}"])
        return "\n".join(linhas)


TEXTOS_V1: Mapping[str, TextoRegra] = {
    "REC-01": TextoRegra(
        "A pontuação simulada ficou na faixa mais baixa.",
        "Um histórico simulado sem atrasos e um relacionamento mais longo "
        "tendem a elevar a pontuação.",
    ),
    "REC-02": TextoRegra(
        "Uma parte muito grande da renda fictícia já está comprometida com dívidas.",
        "Reduzir a parte da renda comprometida com dívidas tende a melhorar o cenário.",
    ),
    "REV-01": TextoRegra(
        "A pontuação simulada ficou numa faixa intermediária.",
        "Um histórico simulado sem atrasos e um relacionamento mais longo "
        "tendem a elevar a pontuação.",
    ),
    "REV-02": TextoRegra(
        "A parte da renda fictícia comprometida com dívidas pede uma análise mais cuidadosa.",
        "Reduzir a parte da renda comprometida com dívidas tende a melhorar o cenário.",
    ),
    "APR-01": TextoRegra(
        "A pontuação simulada ficou numa faixa alta, sem outro fator que pedisse cautela.",
        None,
    ),
}

TEXTOS_POR_VERSAO: Mapping[str, Mapping[str, TextoRegra]] = {"1.0.0": TEXTOS_V1}


def explicar(
    decisao: Decisao,
    textos_por_versao: Mapping[str, Mapping[str, TextoRegra]] = TEXTOS_POR_VERSAO,
) -> Explicacao:
    """Explica a decisão pelas regras acionadas que determinaram o resultado.

    Impacto aqui é o resultado que a regra impõe: só as regras com o mesmo
    resultado da decisão a explicam. Uma regra mais branda que também disparou
    (por exemplo, score alto numa recusa) não é motivo da recusa. O desempate
    segue a ordem das regras na política.
    """
    if decisao.versao_politica not in textos_por_versao:
        raise TextoNaoEncontradoError(f"versão {decisao.versao_politica} sem textos de explicação")
    textos = textos_por_versao[decisao.versao_politica]
    determinantes = [
        regra for regra in decisao.regras_acionadas if regra.resultado is decisao.resultado
    ][:MAXIMO_MOTIVOS]
    sem_texto = [regra.codigo for regra in determinantes if regra.codigo not in textos]
    if sem_texto:
        raise TextoNaoEncontradoError(
            f"versão {decisao.versao_politica}: regras sem texto {', '.join(sem_texto)}"
        )

    if determinantes:
        motivos = tuple(Motivo(r.codigo, textos[r.codigo].motivo) for r in determinantes)
    else:
        motivos = (Motivo(None, MOTIVO_PADRAO),)
    orientacoes = tuple(
        dict.fromkeys(
            orientacao
            for regra in determinantes
            if (orientacao := textos[regra.codigo].orientacao) is not None
        )
    )
    return Explicacao(
        versao_politica=decisao.versao_politica,
        resultado=decisao.resultado,
        resumo=_RESUMOS[decisao.resultado],
        motivos=motivos,
        orientacoes=orientacoes,
    )
