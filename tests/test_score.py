"""Testes do score simulado. Todos os perfis aqui são fictícios."""

from __future__ import annotations

import itertools
from dataclasses import replace

import pytest

from credit_policy.domain.score import (
    PONTOS_BASE,
    SCORE_MAXIMO,
    SCORE_MINIMO,
    VARIAVEIS,
    Contribuicao,
    Faixa,
    FaixaScore,
    PerfilFicticio,
    ResultadoScore,
    ValidacaoError,
    Variavel,
    calcular_score,
    classificar,
)

PERFIL_ANA_FICTICIA = PerfilFicticio(
    renda_mensal_centavos=650_000,
    comprometimento_percentual=25,
    atrasos_simulados_12_meses=0,
    tempo_relacionamento_meses=48,
)

PERFIL_BRUNO_FICTICIO = PerfilFicticio(
    renda_mensal_centavos=150_000,
    comprometimento_percentual=80,
    atrasos_simulados_12_meses=5,
    tempo_relacionamento_meses=3,
)

ENTRADAS_VALIDAS: dict[str, object] = {
    "renda_mensal_centavos": 650_000,
    "comprometimento_percentual": 25,
    "atrasos_simulados_12_meses": 0,
    "tempo_relacionamento_meses": 48,
}


def _fronteiras(variavel: Variavel) -> list[int]:
    return sorted({v for f in variavel.faixas for v in (f.minimo, f.maximo)})


def _grade_de_perfis() -> list[PerfilFicticio]:
    return [
        PerfilFicticio(*valores)
        for valores in itertools.product(*(_fronteiras(v) for v in VARIAVEIS))
    ]


GRADE = _grade_de_perfis()


# --- cálculo -----------------------------------------------------------------


def test_perfil_ana_tem_contribuicoes_e_score_esperados() -> None:
    resultado = calcular_score(PERFIL_ANA_FICTICIA)

    assert [c.pontos for c in resultado.contribuicoes] == [180, 250, 250, 110]
    assert resultado.score == 890
    assert resultado.faixa is FaixaScore.EXCELENTE


def test_perfil_bruno_fica_no_piso() -> None:
    resultado = calcular_score(PERFIL_BRUNO_FICTICIO)

    assert all(c.pontos == 0 for c in resultado.contribuicoes)
    assert resultado.score == PONTOS_BASE
    assert resultado.faixa is FaixaScore.BAIXO


def test_contribuicoes_seguem_a_ordem_das_variaveis_e_registram_o_valor() -> None:
    resultado = calcular_score(PERFIL_ANA_FICTICIA)

    assert [c.variavel for c in resultado.contribuicoes] == [v.nome for v in VARIAVEIS]
    assert [c.valor for c in resultado.contribuicoes] == [650_000, 25, 0, 48]
    assert resultado.contribuicoes[0].faixa == "de R$ 5.000,00 a R$ 9.999,99"


def test_mesmas_entradas_geram_sempre_o_mesmo_resultado() -> None:
    for perfil in GRADE[::13]:
        resultados = {calcular_score(replace(perfil)) for _ in range(3)}
        assert len(resultados) == 1


def test_contribuicoes_somam_o_score_em_toda_a_grade() -> None:
    for perfil in GRADE:
        resultado = calcular_score(perfil)
        assert resultado.pontos_base + sum(c.pontos for c in resultado.contribuicoes) == (
            resultado.score
        )
        assert SCORE_MINIMO <= resultado.score <= SCORE_MAXIMO
        assert resultado.faixa is classificar(resultado.score)


def test_extremos_atingem_minimo_e_maximo_possiveis() -> None:
    melhor = PerfilFicticio(10_000_000, 0, 0, 600)
    pior = PerfilFicticio(0, 100, 12, 0)

    assert calcular_score(melhor).score == SCORE_MAXIMO
    assert calcular_score(pior).score == PONTOS_BASE


@pytest.mark.parametrize(
    ("indice", "melhora_quando_aumenta"),
    [(0, True), (1, False), (2, False), (3, True)],
)
def test_score_e_monotono_em_cada_variavel(indice: int, melhora_quando_aumenta: bool) -> None:
    variavel = VARIAVEIS[indice]
    valores = range(variavel.minimo, variavel.maximo + 1, max(1, variavel.maximo // 500))
    for base in GRADE[::257]:
        scores = [
            calcular_score(replace(base, **{variavel.nome: valor})).score for valor in valores
        ]
        esperado = sorted(scores, reverse=not melhora_quando_aumenta)
        assert scores == esperado


@pytest.mark.parametrize("variavel", VARIAVEIS, ids=lambda v: v.nome)
def test_faixas_cobrem_o_intervalo_sem_lacuna_nem_sobreposicao(variavel: Variavel) -> None:
    assert variavel.faixas[0].minimo == variavel.minimo
    assert variavel.faixas[-1].maximo == variavel.maximo
    for anterior, seguinte in itertools.pairwise(variavel.faixas):
        assert seguinte.minimo == anterior.maximo + 1


def test_pontuacao_maxima_das_variaveis_fecha_o_score_maximo() -> None:
    assert PONTOS_BASE + sum(max(f.pontos for f in v.faixas) for v in VARIAVEIS) == SCORE_MAXIMO


def test_variavel_sem_faixa_para_o_valor_e_rejeitada() -> None:
    com_lacuna = Variavel("x", "X", 0, 10, (Faixa(0, 4, 1, "baixo"), Faixa(6, 10, 2, "alto")))

    with pytest.raises(ValidacaoError, match="sem faixa para o valor 5"):
        com_lacuna.pontuar(5)


# --- faixas de score ---------------------------------------------------------


@pytest.mark.parametrize(
    ("score", "faixa"),
    [
        (0, FaixaScore.BAIXO),
        (399, FaixaScore.BAIXO),
        (400, FaixaScore.MEDIO),
        (599, FaixaScore.MEDIO),
        (600, FaixaScore.BOM),
        (799, FaixaScore.BOM),
        (800, FaixaScore.EXCELENTE),
        (1000, FaixaScore.EXCELENTE),
    ],
)
def test_classificar_respeita_as_fronteiras(score: int, faixa: FaixaScore) -> None:
    assert classificar(score) is faixa


@pytest.mark.parametrize("score", [-1, 1001])
def test_classificar_rejeita_score_fora_do_intervalo(score: int) -> None:
    with pytest.raises(ValidacaoError, match="score fora do intervalo"):
        classificar(score)


# --- validação ---------------------------------------------------------------


def test_de_entradas_aceita_dados_validos() -> None:
    assert PerfilFicticio.de_entradas(ENTRADAS_VALIDAS) == PERFIL_ANA_FICTICIA


@pytest.mark.parametrize("nome", [v.nome for v in VARIAVEIS])
def test_de_entradas_aponta_variavel_ausente(nome: str) -> None:
    sem_campo = {k: v for k, v in ENTRADAS_VALIDAS.items() if k != nome}

    with pytest.raises(ValidacaoError) as erro:
        PerfilFicticio.de_entradas(sem_campo)

    assert erro.value.problemas == (f"{nome}: ausente",)


def test_de_entradas_trata_none_como_ausente() -> None:
    with pytest.raises(ValidacaoError) as erro:
        PerfilFicticio.de_entradas({**ENTRADAS_VALIDAS, "comprometimento_percentual": None})

    assert erro.value.problemas == ("comprometimento_percentual: ausente",)


@pytest.mark.parametrize("valor", [True, 1.5, "100", [1]])
def test_de_entradas_rejeita_tipo_nao_inteiro(valor: object) -> None:
    with pytest.raises(ValidacaoError, match="deve ser inteiro"):
        PerfilFicticio.de_entradas({**ENTRADAS_VALIDAS, "renda_mensal_centavos": valor})


@pytest.mark.parametrize("variavel", VARIAVEIS, ids=lambda v: v.nome)
@pytest.mark.parametrize("deslocamento", ["abaixo", "acima"])
def test_de_entradas_rejeita_valor_fora_do_intervalo(variavel: Variavel, deslocamento: str) -> None:
    valor = variavel.minimo - 1 if deslocamento == "abaixo" else variavel.maximo + 1

    with pytest.raises(ValidacaoError) as erro:
        PerfilFicticio.de_entradas({**ENTRADAS_VALIDAS, variavel.nome: valor})

    assert erro.value.problemas == (
        f"{variavel.nome}: {valor} fora do intervalo [{variavel.minimo}, {variavel.maximo}]",
    )


def test_de_entradas_rejeita_variavel_desconhecida() -> None:
    with pytest.raises(ValidacaoError) as erro:
        PerfilFicticio.de_entradas({**ENTRADAS_VALIDAS, "idade": 30})

    assert erro.value.problemas == ("idade: variável desconhecida",)


def test_de_entradas_reune_todos_os_problemas_de_uma_vez() -> None:
    with pytest.raises(ValidacaoError) as erro:
        PerfilFicticio.de_entradas({"comprometimento_percentual": 101, "extra": 1})

    assert erro.value.problemas == (
        "renda_mensal_centavos: ausente",
        "comprometimento_percentual: 101 fora do intervalo [0, 100]",
        "atrasos_simulados_12_meses: ausente",
        "tempo_relacionamento_meses: ausente",
        "extra: variável desconhecida",
    )
    assert str(erro.value).startswith("renda_mensal_centavos: ausente; ")


def test_construcao_direta_tambem_valida() -> None:
    with pytest.raises(ValidacaoError, match="tempo_relacionamento_meses: -1"):
        PerfilFicticio(650_000, 25, 0, -1)


# --- resultado ---------------------------------------------------------------


def test_resultado_rejeita_contribuicoes_que_nao_somam_o_score() -> None:
    contribuicao = Contribuicao("x", "X", 1, 50, "faixa")

    with pytest.raises(ValueError, match="contribuições somam 150, score é 151"):
        ResultadoScore(151, FaixaScore.BAIXO, PONTOS_BASE, (contribuicao,))


def test_resultado_rejeita_faixa_incompativel_com_o_score() -> None:
    with pytest.raises(ValueError, match="faixa bom incompatível com 100"):
        ResultadoScore(100, FaixaScore.BOM, PONTOS_BASE, ())


def test_detalhar_exibe_base_cada_contribuicao_e_total() -> None:
    texto = calcular_score(PERFIL_ANA_FICTICIA).detalhar()

    assert texto.splitlines() == [
        "Pontos base                                             100",
        "Renda mensal fictícia (de R$ 5.000,00 a R$ 9.999,99)   +180",
        "Comprometimento da renda (até 30%)                     +250",
        "Histórico simulado de atrasos (nenhum atraso)          +250",
        "Tempo de relacionamento fictício (de 36 a 59 meses)    +110",
        "Score                                                   890  [excelente]",
    ]
