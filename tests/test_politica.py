"""Testes da política simulada. Todos os perfis e versões aqui são fictícios."""

from __future__ import annotations

import itertools
from dataclasses import replace

import pytest

from credit_policy.domain.politica import (
    POLITICA_V1,
    CatalogoPoliticas,
    Decisao,
    PoliticaNaoEncontradaError,
    PoliticaVersao,
    RegraAcionada,
    RegraComprometimentoAcima,
    RegraFaixaScore,
    ResultadoDecisao,
    VersaoConflitanteError,
)
from credit_policy.domain.score import (
    VARIAVEIS,
    FaixaScore,
    PerfilFicticio,
    ValidacaoError,
    calcular_score,
)

APROVADO = ResultadoDecisao.APROVADO
REVISAO = ResultadoDecisao.REVISAO_MANUAL
RECUSADO = ResultadoDecisao.RECUSADO

# score 890 (excelente), comprometimento 25%
PERFIL_ANA_FICTICIA = PerfilFicticio(650_000, 25, 0, 48)
# score 560 (médio), comprometimento 40%
PERFIL_CAIO_FICTICIO = PerfilFicticio(250_000, 40, 1, 12)
# score 100 (baixo), comprometimento 80%
PERFIL_BRUNO_FICTICIO = PerfilFicticio(150_000, 80, 5, 3)
# score 800 (excelente), comprometimento 60%
PERFIL_DORA_FICTICIA = PerfilFicticio(1_000_000, 60, 0, 60)
# score 750 (bom), comprometimento 75%
PERFIL_EDU_FICTICIO = PerfilFicticio(1_000_000, 75, 0, 60)

POLITICA_V2_FICTICIA = PoliticaVersao(
    versao="2.0.0",
    regras=(
        RegraFaixaScore("REC-01", "score na faixa baixo", RECUSADO, frozenset({FaixaScore.BAIXO})),
        RegraFaixaScore(
            "APR-01",
            "score na faixa médio ou acima",
            APROVADO,
            frozenset({FaixaScore.MEDIO, FaixaScore.BOM, FaixaScore.EXCELENTE}),
        ),
    ),
    resultado_padrao=REVISAO,
)

GRADE = [
    PerfilFicticio(*valores)
    for valores in itertools.product(
        *(sorted({v for f in var.faixas for v in (f.minimo, f.maximo)}) for var in VARIAVEIS)
    )
]


def _codigos(decisao: Decisao) -> list[str]:
    return [regra.codigo for regra in decisao.regras_acionadas]


# --- três faixas de resultado ------------------------------------------------


def test_score_alto_e_comprometimento_baixo_aprova() -> None:
    decisao = POLITICA_V1.decidir(PERFIL_ANA_FICTICIA)

    assert decisao.resultado is APROVADO
    assert _codigos(decisao) == ["APR-01"]


def test_score_medio_vai_para_revisao_manual() -> None:
    decisao = POLITICA_V1.decidir(PERFIL_CAIO_FICTICIO)

    assert decisao.resultado is REVISAO
    assert _codigos(decisao) == ["REV-01"]


def test_score_baixo_e_comprometimento_alto_recusa() -> None:
    decisao = POLITICA_V1.decidir(PERFIL_BRUNO_FICTICIO)

    assert decisao.resultado is RECUSADO
    assert _codigos(decisao) == ["REC-01", "REC-02", "REV-02"]


def test_comprometimento_entre_51_e_70_rebaixa_aprovacao_para_revisao() -> None:
    decisao = POLITICA_V1.decidir(PERFIL_DORA_FICTICIA)

    assert decisao.faixa_score is FaixaScore.EXCELENTE
    assert decisao.resultado is REVISAO
    assert _codigos(decisao) == ["REV-02", "APR-01"]


def test_comprometimento_acima_de_70_recusa_mesmo_com_score_bom() -> None:
    decisao = POLITICA_V1.decidir(PERFIL_EDU_FICTICIO)

    assert decisao.faixa_score is FaixaScore.BOM
    assert decisao.resultado is RECUSADO
    assert _codigos(decisao) == ["REC-02", "REV-02", "APR-01"]


@pytest.mark.parametrize(
    ("comprometimento", "esperado"),
    [(50, APROVADO), (51, REVISAO), (70, REVISAO), (71, RECUSADO)],
)
def test_fronteiras_do_comprometimento(comprometimento: int, esperado: ResultadoDecisao) -> None:
    perfil = PerfilFicticio(1_000_000, comprometimento, 0, 600)

    assert POLITICA_V1.decidir(perfil).resultado is esperado


# --- versão e regras registradas na decisão ----------------------------------


def test_decisao_registra_versao_score_e_regras_como_estavam() -> None:
    decisao = POLITICA_V1.decidir(PERFIL_CAIO_FICTICIO)

    assert decisao == Decisao(
        versao_politica="1.0.0",
        resultado=REVISAO,
        score=560,
        faixa_score=FaixaScore.MEDIO,
        regras_acionadas=(RegraAcionada("REV-01", "score na faixa médio", REVISAO),),
    )
    assert not decisao.por_padrao


def test_regras_determinantes_sao_as_que_impoem_o_resultado() -> None:
    decisao = POLITICA_V1.decidir(PERFIL_EDU_FICTICIO)

    assert [r.codigo for r in decisao.regras_determinantes] == ["REC-02"]
    assert POLITICA_V1.decidir(PERFIL_BRUNO_FICTICIO).regras_determinantes == (
        RegraAcionada("REC-01", "score na faixa baixo", RECUSADO),
        RegraAcionada("REC-02", "comprometimento acima de 70%", RECUSADO),
    )


def test_sem_regra_acionada_vale_o_resultado_padrao_da_versao() -> None:
    politica = PoliticaVersao(
        "0.1.0", (RegraComprometimentoAcima("REC-99", "acima de 90%", RECUSADO, 90),), REVISAO
    )

    decisao = politica.decidir(PERFIL_ANA_FICTICIA)

    assert decisao.resultado is REVISAO
    assert decisao.por_padrao
    assert decisao.regras_acionadas == ()


def test_propriedades_da_v1_em_toda_a_grade() -> None:
    severidade = [APROVADO, REVISAO, RECUSADO]
    for perfil in GRADE:
        decisao = POLITICA_V1.decidir(perfil)
        assert decisao.versao_politica == "1.0.0"
        assert decisao.regras_acionadas, "as faixas de score da v1 cobrem todos os perfis"
        assert decisao.resultado is max(
            (r.resultado for r in decisao.regras_acionadas), key=severidade.index
        )
        assert decisao.score == calcular_score(perfil).score
        if perfil.comprometimento_percentual > 50 or decisao.faixa_score is FaixaScore.BAIXO:
            assert decisao.resultado is not APROVADO
        if perfil.comprometimento_percentual > 70:
            assert decisao.resultado is RECUSADO


def test_mesmo_perfil_e_versao_geram_sempre_a_mesma_decisao() -> None:
    for perfil in GRADE[::37]:
        assert len({POLITICA_V1.decidir(replace(perfil)) for _ in range(3)}) == 1


# --- versionamento -----------------------------------------------------------


def test_nova_versao_nao_altera_decisao_historica() -> None:
    catalogo = CatalogoPoliticas([POLITICA_V1])
    historica = catalogo.obter("1.0.0").decidir(PERFIL_CAIO_FICTICIO)

    catalogo.registrar(POLITICA_V2_FICTICIA)

    assert catalogo.reproduzir(historica, PERFIL_CAIO_FICTICIO) == historica
    assert historica.resultado is REVISAO
    nova = catalogo.obter("2.0.0").decidir(PERFIL_CAIO_FICTICIO)
    assert nova.resultado is APROVADO
    assert nova.versao_politica == "2.0.0"


def test_catalogo_recusa_outro_conteudo_sob_versao_existente() -> None:
    catalogo = CatalogoPoliticas([POLITICA_V1])
    alterada = replace(POLITICA_V1, resultado_padrao=APROVADO)

    with pytest.raises(VersaoConflitanteError, match=r"1\.0\.0 já registrada"):
        catalogo.registrar(alterada)

    assert catalogo.obter("1.0.0") is POLITICA_V1


def test_registrar_a_mesma_versao_de_novo_e_idempotente() -> None:
    catalogo = CatalogoPoliticas([POLITICA_V1, POLITICA_V1])

    catalogo.registrar(replace(POLITICA_V1))

    assert catalogo.versoes() == ("1.0.0",)


def test_catalogo_lista_versoes_na_ordem_de_registro() -> None:
    catalogo = CatalogoPoliticas([POLITICA_V2_FICTICIA, POLITICA_V1])

    assert catalogo.versoes() == ("2.0.0", "1.0.0")


def test_versao_inexistente_gera_erro_tipado() -> None:
    catalogo = CatalogoPoliticas()

    with pytest.raises(PoliticaNaoEncontradaError, match=r"3\.0\.0 não encontrada"):
        catalogo.obter("3.0.0")


def test_reproduzir_decisao_de_versao_desconhecida_falha() -> None:
    decisao = POLITICA_V1.decidir(PERFIL_ANA_FICTICIA)

    with pytest.raises(PoliticaNaoEncontradaError):
        CatalogoPoliticas([POLITICA_V2_FICTICIA]).reproduzir(decisao, PERFIL_ANA_FICTICIA)


# --- validação da política ---------------------------------------------------


def test_politica_sem_versao_e_sem_regras_e_rejeitada() -> None:
    with pytest.raises(ValidacaoError) as erro:
        PoliticaVersao("  ", (), REVISAO)

    assert erro.value.problemas == ("versao: vazia", "regras: nenhuma regra definida")


def test_politica_com_codigo_de_regra_duplicado_e_rejeitada() -> None:
    regra = RegraComprometimentoAcima("REC-02", "acima de 70%", RECUSADO, 70)

    with pytest.raises(ValidacaoError) as erro:
        PoliticaVersao("9.9.9", (regra, replace(regra, limite_percentual=80)), REVISAO)

    assert erro.value.problemas == ("regras: código duplicado REC-02",)
