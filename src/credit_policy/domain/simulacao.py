"""Simulação de versões da política sobre uma carteira sintética.

A carteira sai de um gerador com semente própria: a mesma semente produz
sempre os mesmos perfis, e nenhum estado global de aleatoriedade é tocado.
Os perfis têm só um identificador sequencial e as quatro variáveis fictícias
do score, sem nome, documento ou qualquer atributo de pessoa real.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from credit_policy.domain.politica import PoliticaVersao, ResultadoDecisao
from credit_policy.domain.score import VARIAVEIS, FaixaScore, PerfilFicticio, ValidacaoError

TAMANHO_MAXIMO_CARTEIRA = 100_000
MOTIVO_PADRAO = "padrão"


@dataclass(frozen=True)
class PerfilSintetico:
    identificador: str
    perfil: PerfilFicticio


def gerar_carteira(semente: int, tamanho: int) -> tuple[PerfilSintetico, ...]:
    """Sorteia uma faixa de cada variável e um valor dentro dela.

    Sortear a faixa antes do valor evita que intervalos largos (a renda vai
    até R$ 100.000,00) concentrem quase todos os perfis numa faixa só.
    """
    if isinstance(tamanho, bool) or not 1 <= tamanho <= TAMANHO_MAXIMO_CARTEIRA:
        raise ValidacaoError(
            (f"tamanho: {tamanho} fora do intervalo [1, {TAMANHO_MAXIMO_CARTEIRA}]",)
        )
    gerador = random.Random(semente)
    largura = len(str(tamanho))
    carteira = []
    for indice in range(1, tamanho + 1):
        valores = []
        for variavel in VARIAVEIS:
            faixa = gerador.choice(variavel.faixas)
            valores.append(gerador.randint(faixa.minimo, faixa.maximo))
        carteira.append(PerfilSintetico(f"FICT-{indice:0{largura}d}", PerfilFicticio(*valores)))
    return tuple(carteira)


@dataclass(frozen=True)
class ResultadoSimulacao:
    versao_politica: str
    total: int
    por_resultado: dict[ResultadoDecisao, int]
    por_faixa_e_resultado: dict[tuple[FaixaScore, ResultadoDecisao], int]
    por_motivo_principal: dict[str, int]
    resultados: tuple[ResultadoDecisao, ...]


def simular(carteira: Sequence[PerfilSintetico], politica: PoliticaVersao) -> ResultadoSimulacao:
    if not carteira:
        raise ValidacaoError(("carteira: vazia",))
    decisoes = [politica.decidir(item.perfil) for item in carteira]
    por_resultado = Counter(decisao.resultado for decisao in decisoes)
    por_faixa = Counter((decisao.faixa_score, decisao.resultado) for decisao in decisoes)
    por_motivo = Counter(
        decisao.regras_determinantes[0].codigo if decisao.regras_determinantes else MOTIVO_PADRAO
        for decisao in decisoes
    )
    return ResultadoSimulacao(
        versao_politica=politica.versao,
        total=len(decisoes),
        por_resultado={r: por_resultado[r] for r in ResultadoDecisao},
        por_faixa_e_resultado={
            (f, r): por_faixa[(f, r)] for f in FaixaScore for r in ResultadoDecisao
        },
        por_motivo_principal=dict(sorted(por_motivo.items())),
        resultados=tuple(decisao.resultado for decisao in decisoes),
    )


@dataclass(frozen=True)
class Comparacao:
    base: ResultadoSimulacao
    candidata: ResultadoSimulacao
    transicoes: dict[tuple[ResultadoDecisao, ResultadoDecisao], int]

    @property
    def perfis_alterados(self) -> int:
        return sum(self.transicoes.values())

    def tabela(self) -> str:
        """Resumo em Markdown das diferenças entre as duas versões."""
        base, candidata = self.base, self.candidata
        cabecalho = f"| {{}} | {base.versao_politica} | {candidata.versao_politica} | Diferença |"
        separador = "| --- | ---: | ---: | ---: |"

        def linha(rotulo: str, antes: int, depois: int) -> str:
            return (
                f"| {rotulo} | {_contagem(antes, base.total)} "
                f"| {_contagem(depois, candidata.total)} | {depois - antes:+d} |"
            )

        partes = [
            f"Carteira sintética com {base.total} perfis fictícios.",
            "",
            cabecalho.format("Resultado"),
            separador,
            *(
                linha(r.value, base.por_resultado[r], candidata.por_resultado[r])
                for r in ResultadoDecisao
            ),
            "",
            cabecalho.format("Faixa de score / resultado"),
            separador,
            *(
                linha(f"{f.value} / {r.value}", antes, candidata.por_faixa_e_resultado[(f, r)])
                for (f, r), antes in base.por_faixa_e_resultado.items()
                if antes or candidata.por_faixa_e_resultado[(f, r)]
            ),
            "",
            cabecalho.format("Motivo principal"),
            separador,
            *(
                linha(
                    motivo,
                    base.por_motivo_principal.get(motivo, 0),
                    candidata.por_motivo_principal.get(motivo, 0),
                )
                for motivo in sorted(
                    base.por_motivo_principal.keys() | candidata.por_motivo_principal.keys()
                )
            ),
            "",
            "| Mudança de resultado | Perfis |",
            "| --- | ---: |",
            *(
                f"| {antes.value} → {depois.value} | {quantidade} |"
                for (antes, depois), quantidade in self.transicoes.items()
            ),
            f"| total alterado | {_contagem(self.perfis_alterados, base.total)} |",
        ]
        return "\n".join(partes)


def comparar(
    carteira: Sequence[PerfilSintetico], base: PoliticaVersao, candidata: PoliticaVersao
) -> Comparacao:
    if base.versao == candidata.versao:
        raise ValidacaoError((f"versões iguais: {base.versao}",))
    simulacao_base = simular(carteira, base)
    simulacao_candidata = simular(carteira, candidata)
    mudancas = Counter(
        (antes, depois)
        for antes, depois in zip(
            simulacao_base.resultados, simulacao_candidata.resultados, strict=True
        )
        if antes is not depois
    )
    return Comparacao(
        base=simulacao_base,
        candidata=simulacao_candidata,
        transicoes={
            (antes, depois): mudancas[(antes, depois)]
            for antes in ResultadoDecisao
            for depois in ResultadoDecisao
            if mudancas[(antes, depois)]
        },
    )


def _contagem(quantidade: int, total: int) -> str:
    # Percentual com uma casa em aritmética inteira, arredondando metade para cima.
    permil = (quantidade * 2000 + total) // (2 * total)
    return f"{quantidade} ({permil // 10},{permil % 10}%)"
