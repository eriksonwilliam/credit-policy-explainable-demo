"""Testes da simulação. Carteiras, perfis e versões aqui são fictícios."""

from __future__ import annotations

import dataclasses
import re
from pathlib import Path

import pytest

from credit_policy.domain.politica import (
    POLITICA_V1,
    PoliticaVersao,
    Regra,
    RegraComprometimentoAcima,
    ResultadoDecisao,
)
from credit_policy.domain.score import VARIAVEIS, FaixaScore, ValidacaoError
from credit_policy.domain.simulacao import (
    MOTIVO_PADRAO,
    TAMANHO_MAXIMO_CARTEIRA,
    PerfilSintetico,
    _contagem,
    comparar,
    gerar_carteira,
    simular,
)

APROVADO = ResultadoDecisao.APROVADO
REVISAO = ResultadoDecisao.REVISAO_MANUAL
RECUSADO = ResultadoDecisao.RECUSADO

README = Path(__file__).resolve().parents[1] / "README.md"


def _sobe_limite_da_rev_02(regra: Regra) -> Regra:
    if isinstance(regra, RegraComprometimentoAcima) and regra.codigo == "REV-02":
        return dataclasses.replace(
            regra, descricao="comprometimento acima de 60%", limite_percentual=60
        )
    return regra


CANDIDATA_FICTICIA = dataclasses.replace(
    POLITICA_V1,
    versao="1.1.0-candidata",
    regras=tuple(_sobe_limite_da_rev_02(r) for r in POLITICA_V1.regras),
)

CARTEIRA = gerar_carteira(2026, 1000)


# --- carteira sintética ------------------------------------------------------


def test_mesma_semente_gera_a_mesma_carteira() -> None:
    assert gerar_carteira(7, 300) == gerar_carteira(7, 300)


def test_sementes_diferentes_geram_carteiras_diferentes() -> None:
    assert gerar_carteira(7, 300) != gerar_carteira(8, 300)


def test_carteira_menor_e_prefixo_da_maior_com_a_mesma_semente() -> None:
    menor = [item.perfil for item in gerar_carteira(7, 50)]
    maior = [item.perfil for item in gerar_carteira(7, 300)]

    assert menor == maior[:50]


def test_carteira_nao_altera_o_gerador_global() -> None:
    import random

    random.seed(123)
    esperado = random.random()
    random.seed(123)
    gerar_carteira(1, 10)

    assert random.random() == esperado


def test_identificadores_sao_sinteticos_unicos_e_sequenciais() -> None:
    identificadores = [item.identificador for item in CARTEIRA]

    assert identificadores[0] == "FICT-0001"
    assert identificadores[-1] == "FICT-1000"
    assert len(set(identificadores)) == len(identificadores)
    assert all(re.fullmatch(r"FICT-\d{4}", i) for i in identificadores)


def test_perfil_sintetico_so_tem_identificador_e_variaveis_ficticias() -> None:
    assert [c.name for c in dataclasses.fields(PerfilSintetico)] == ["identificador", "perfil"]
    assert [c.name for c in dataclasses.fields(CARTEIRA[0].perfil)] == [v.nome for v in VARIAVEIS]


def test_carteira_cobre_todas_as_faixas_de_todas_as_variaveis() -> None:
    for variavel in VARIAVEIS:
        faixas = {
            variavel.pontuar(getattr(item.perfil, variavel.nome)).descricao for item in CARTEIRA
        }
        assert faixas == {f.descricao for f in variavel.faixas}, variavel.nome


@pytest.mark.parametrize("tamanho", [0, -1, TAMANHO_MAXIMO_CARTEIRA + 1, True])
def test_tamanho_fora_do_intervalo_e_rejeitado(tamanho: int) -> None:
    with pytest.raises(ValidacaoError, match="tamanho"):
        gerar_carteira(1, tamanho)


def test_largura_do_identificador_acompanha_o_tamanho() -> None:
    assert [i.identificador for i in gerar_carteira(1, 3)] == ["FICT-1", "FICT-2", "FICT-3"]


# --- simulação ---------------------------------------------------------------


def test_simulacao_conta_cada_decisao_uma_vez_em_cada_distribuicao() -> None:
    resultado = simular(CARTEIRA, POLITICA_V1)

    assert resultado.versao_politica == "1.0.0"
    assert resultado.total == len(CARTEIRA)
    assert sum(resultado.por_resultado.values()) == len(CARTEIRA)
    assert sum(resultado.por_faixa_e_resultado.values()) == len(CARTEIRA)
    assert sum(resultado.por_motivo_principal.values()) == len(CARTEIRA)
    for decisao in ResultadoDecisao:
        assert resultado.por_resultado[decisao] == sum(
            n for (_, r), n in resultado.por_faixa_e_resultado.items() if r is decisao
        )


def test_simulacao_reflete_as_decisoes_individuais() -> None:
    resultado = simular(CARTEIRA, POLITICA_V1)

    assert resultado.resultados == tuple(
        POLITICA_V1.decidir(item.perfil).resultado for item in CARTEIRA
    )


def test_simulacao_cobre_os_tres_resultados_e_todas_as_faixas_de_score() -> None:
    resultado = simular(CARTEIRA, POLITICA_V1)

    assert all(resultado.por_resultado[r] > 0 for r in ResultadoDecisao)
    for faixa in FaixaScore:
        assert sum(n for (f, _), n in resultado.por_faixa_e_resultado.items() if f is faixa)


def test_motivo_principal_e_a_primeira_regra_determinante() -> None:
    resultado = simular(CARTEIRA, POLITICA_V1)
    esperado: dict[str, int] = {}
    for item in CARTEIRA:
        codigo = POLITICA_V1.decidir(item.perfil).regras_determinantes[0].codigo
        esperado[codigo] = esperado.get(codigo, 0) + 1

    assert resultado.por_motivo_principal == dict(sorted(esperado.items()))


def test_sem_regra_acionada_o_motivo_principal_e_o_padrao() -> None:
    politica = PoliticaVersao(
        "0.1.0", (RegraComprometimentoAcima("REC-99", "acima de 100%", RECUSADO, 100),), REVISAO
    )

    resultado = simular(CARTEIRA, politica)

    assert resultado.por_motivo_principal == {MOTIVO_PADRAO: len(CARTEIRA)}


def test_carteira_vazia_e_rejeitada() -> None:
    with pytest.raises(ValidacaoError, match="carteira: vazia"):
        simular((), POLITICA_V1)


# --- comparação --------------------------------------------------------------


def test_comparacao_e_deterministica_para_a_mesma_semente() -> None:
    primeira = comparar(gerar_carteira(42, 400), POLITICA_V1, CANDIDATA_FICTICIA)
    segunda = comparar(gerar_carteira(42, 400), POLITICA_V1, CANDIDATA_FICTICIA)

    assert primeira == segunda
    assert primeira.tabela() == segunda.tabela()


def test_transicoes_explicam_a_variacao_de_cada_resultado() -> None:
    comparacao = comparar(CARTEIRA, POLITICA_V1, CANDIDATA_FICTICIA)

    for decisao in ResultadoDecisao:
        entradas = sum(n for (_, depois), n in comparacao.transicoes.items() if depois is decisao)
        saidas = sum(n for (antes, _), n in comparacao.transicoes.items() if antes is decisao)
        variacao = (
            comparacao.candidata.por_resultado[decisao] - comparacao.base.por_resultado[decisao]
        )
        assert variacao == entradas - saidas
    assert all(antes is not depois for antes, depois in comparacao.transicoes)


def test_subir_o_limite_da_revisao_so_move_revisao_para_aprovado() -> None:
    comparacao = comparar(CARTEIRA, POLITICA_V1, CANDIDATA_FICTICIA)

    assert set(comparacao.transicoes) == {(REVISAO, APROVADO)}
    assert comparacao.perfis_alterados > 0


def test_versoes_com_as_mesmas_regras_nao_alteram_nenhum_perfil() -> None:
    copia = dataclasses.replace(POLITICA_V1, versao="1.0.1")

    comparacao = comparar(CARTEIRA, POLITICA_V1, copia)

    assert comparacao.transicoes == {}
    assert comparacao.base.por_resultado == comparacao.candidata.por_resultado
    assert comparacao.tabela().endswith("| total alterado | 0 (0,0%) |")


def test_comparar_a_mesma_versao_e_rejeitado() -> None:
    with pytest.raises(ValidacaoError, match=r"versões iguais: 1\.0\.0"):
        comparar(CARTEIRA, POLITICA_V1, POLITICA_V1)


def test_tabela_traz_as_quatro_secoes_e_omite_linhas_zeradas() -> None:
    tabela = comparar(CARTEIRA, POLITICA_V1, CANDIDATA_FICTICIA).tabela()

    assert tabela.startswith("Carteira sintética com 1000 perfis fictícios.")
    for titulo in ("Resultado", "Faixa de score / resultado", "Motivo principal"):
        assert f"| {titulo} | 1.0.0 | 1.1.0-candidata | Diferença |" in tabela
    assert "| Mudança de resultado | Perfis |" in tabela
    assert "| revisão manual → aprovado |" in tabela
    # comprometimento acima de 70% zera essa contribuição: excelente nunca é recusado
    assert "excelente / recusado" not in tabela


@pytest.mark.parametrize(
    ("quantidade", "total", "texto"),
    [
        (0, 7, "0 (0,0%)"),
        (1, 3, "1 (33,3%)"),
        (2, 3, "2 (66,7%)"),
        (1, 16, "1 (6,3%)"),
        (1, 8, "1 (12,5%)"),
        (5, 5, "5 (100,0%)"),
    ],
)
def test_percentual_com_uma_casa_em_aritmetica_inteira(
    quantidade: int, total: int, texto: str
) -> None:
    assert _contagem(quantidade, total) == texto


def test_readme_traz_a_tabela_real_do_exemplo() -> None:
    conteudo = README.read_text(encoding="utf-8")
    exemplo = conteudo.split("<!-- exemplo-simulacao:inicio -->\n", 1)[1]
    exemplo = exemplo.split("\n<!-- exemplo-simulacao:fim -->", 1)[0]

    assert exemplo == comparar(CARTEIRA, POLITICA_V1, CANDIDATA_FICTICIA).tabela()
