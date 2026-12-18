"""Testes da explicação. Todos os perfis aqui são fictícios."""

from __future__ import annotations

import itertools
import re
import unicodedata
from pathlib import Path

import pytest

from credit_policy.domain.explicacao import (
    AVISO,
    MAXIMO_MOTIVOS,
    MOTIVO_PADRAO,
    TEXTOS_POR_VERSAO,
    TEXTOS_V1,
    Explicacao,
    Motivo,
    TextoNaoEncontradoError,
    TextoRegra,
    explicar,
)
from credit_policy.domain.politica import (
    POLITICA_V1,
    Decisao,
    PoliticaVersao,
    RegraAcionada,
    RegraComprometimentoAcima,
    ResultadoDecisao,
)
from credit_policy.domain.score import VARIAVEIS, FaixaScore, PerfilFicticio

APROVADO = ResultadoDecisao.APROVADO
REVISAO = ResultadoDecisao.REVISAO_MANUAL
RECUSADO = ResultadoDecisao.RECUSADO

PERFIL_ANA_FICTICIA = PerfilFicticio(650_000, 25, 0, 48)
PERFIL_CAIO_FICTICIO = PerfilFicticio(250_000, 40, 1, 12)
PERFIL_BRUNO_FICTICIO = PerfilFicticio(150_000, 80, 5, 3)
PERFIL_DORA_FICTICIA = PerfilFicticio(1_000_000, 60, 0, 60)
PERFIL_EDU_FICTICIO = PerfilFicticio(1_000_000, 75, 0, 60)

GRADE = [
    PerfilFicticio(*valores)
    for valores in itertools.product(
        *(sorted({v for f in var.faixas for v in (f.minimo, f.maximo)}) for var in VARIAVEIS)
    )
]

README = Path(__file__).resolve().parents[1] / "README.md"

TERMOS_SENSIVEIS = (
    "idade",
    "sexo",
    "genero",
    "raca",
    "cor da pele",
    "etnia",
    "religiao",
    "nacionalidade",
    "estado civil",
    "deficiencia",
    "orientacao sexual",
    "cep",
    "endereco",
    "cpf",
    "bairro",
)
TERMOS_DE_PROMESSA = ("garant", "certamente", "sera aprovad", "com certeza", "recomendamos")


def _sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def _todos_os_textos() -> list[str]:
    textos = [AVISO, MOTIVO_PADRAO]
    for texto in TEXTOS_V1.values():
        textos.append(texto.motivo)
        if texto.orientacao is not None:
            textos.append(texto.orientacao)
    return textos


def _codigos(explicacao: Explicacao) -> list[str | None]:
    return [motivo.codigo_regra for motivo in explicacao.motivos]


# --- três resultados ---------------------------------------------------------


def test_aprovado_explica_pela_pontuacao_alta_sem_orientacao() -> None:
    explicacao = explicar(POLITICA_V1.decidir(PERFIL_ANA_FICTICIA))

    assert explicacao.resultado is APROVADO
    assert explicacao.resumo == "A simulação resultou em aprovação."
    assert _codigos(explicacao) == ["APR-01"]
    assert explicacao.orientacoes == ()


def test_revisao_explica_pela_faixa_intermediaria() -> None:
    explicacao = explicar(POLITICA_V1.decidir(PERFIL_CAIO_FICTICIO))

    assert explicacao.resultado is REVISAO
    assert _codigos(explicacao) == ["REV-01"]
    assert explicacao.orientacoes == (TEXTOS_V1["REV-01"].orientacao,)


def test_recusa_lista_os_dois_motivos_determinantes_em_ordem() -> None:
    explicacao = explicar(POLITICA_V1.decidir(PERFIL_BRUNO_FICTICIO))

    assert explicacao.resultado is RECUSADO
    assert _codigos(explicacao) == ["REC-01", "REC-02"]
    assert explicacao.orientacoes == (
        TEXTOS_V1["REC-01"].orientacao,
        TEXTOS_V1["REC-02"].orientacao,
    )


def test_regra_mais_branda_que_disparou_nao_vira_motivo() -> None:
    decisao = POLITICA_V1.decidir(PERFIL_EDU_FICTICIO)

    assert [r.codigo for r in decisao.regras_acionadas] == ["REC-02", "REV-02", "APR-01"]
    assert _codigos(explicar(decisao)) == ["REC-02"]


def test_score_excelente_com_comprometimento_moderado_explica_a_revisao() -> None:
    explicacao = explicar(POLITICA_V1.decidir(PERFIL_DORA_FICTICIA))

    assert explicacao.resultado is REVISAO
    assert _codigos(explicacao) == ["REV-02"]


# --- correspondência com as regras acionadas ---------------------------------


def test_motivos_correspondem_as_regras_acionadas_em_toda_a_grade() -> None:
    for perfil in GRADE:
        decisao = POLITICA_V1.decidir(perfil)
        explicacao = explicar(decisao)
        acionadas = [r.codigo for r in decisao.regras_acionadas]
        codigos = _codigos(explicacao)

        assert 1 <= len(explicacao.motivos) <= MAXIMO_MOTIVOS
        assert all(codigo in acionadas for codigo in codigos)
        assert codigos == [c for c in acionadas if c in codigos], "ordem da política"
        assert explicacao.resultado is decisao.resultado
        for motivo in explicacao.motivos:
            assert motivo.codigo_regra is not None
            assert motivo.texto == TEXTOS_V1[motivo.codigo_regra].motivo


def test_limita_a_tres_motivos() -> None:
    regras = tuple(RegraAcionada(f"REC-0{i}", f"regra {i}", RECUSADO) for i in range(1, 6))
    textos = {r.codigo: TextoRegra(f"motivo {r.codigo}", None) for r in regras}
    decisao = Decisao("teste", RECUSADO, 100, FaixaScore.BAIXO, regras)

    explicacao = explicar(decisao, {"teste": textos})

    assert _codigos(explicacao) == ["REC-01", "REC-02", "REC-03"]


def test_orientacoes_repetidas_aparecem_uma_vez() -> None:
    regras = (RegraAcionada("A", "a", RECUSADO), RegraAcionada("B", "b", RECUSADO))
    textos = {"A": TextoRegra("motivo a", "mesma dica"), "B": TextoRegra("motivo b", "mesma dica")}
    decisao = Decisao("teste", RECUSADO, 100, FaixaScore.BAIXO, regras)

    assert explicar(decisao, {"teste": textos}).orientacoes == ("mesma dica",)


def test_decisao_pelo_resultado_padrao_diz_isso() -> None:
    politica = PoliticaVersao(
        "0.1.0", (RegraComprometimentoAcima("REC-99", "acima de 90%", RECUSADO, 90),), REVISAO
    )
    decisao = politica.decidir(PERFIL_ANA_FICTICIA)

    explicacao = explicar(decisao, {"0.1.0": {}})

    assert explicacao.motivos == (Motivo(None, MOTIVO_PADRAO),)
    assert explicacao.orientacoes == ()


def test_toda_regra_da_v1_tem_texto() -> None:
    assert {regra.codigo for regra in POLITICA_V1.regras} == set(TEXTOS_V1)
    assert TEXTOS_POR_VERSAO[POLITICA_V1.versao] is TEXTOS_V1


# --- erros -------------------------------------------------------------------


def test_versao_sem_textos_gera_erro_tipado() -> None:
    decisao = POLITICA_V1.decidir(PERFIL_ANA_FICTICIA)

    with pytest.raises(TextoNaoEncontradoError, match=r"versão 1\.0\.0 sem textos"):
        explicar(decisao, {})


def test_regra_determinante_sem_texto_gera_erro_tipado() -> None:
    decisao = POLITICA_V1.decidir(PERFIL_BRUNO_FICTICIO)

    with pytest.raises(TextoNaoEncontradoError, match="regras sem texto REC-01, REC-02"):
        explicar(decisao, {"1.0.0": {}})


# --- conteúdo dos textos -----------------------------------------------------


@pytest.mark.parametrize("texto", _todos_os_textos())
def test_texto_nao_usa_variavel_sensivel(texto: str) -> None:
    normalizado = _sem_acento(texto)

    for termo in TERMOS_SENSIVEIS:
        assert not re.search(rf"\b{termo}\b", normalizado), termo


@pytest.mark.parametrize("texto", _todos_os_textos())
def test_texto_nao_expoe_limites_nem_promete_resultado(texto: str) -> None:
    normalizado = _sem_acento(texto)

    assert not re.search(r"\d", texto), "texto não deve citar limite, ponto ou dado"
    for termo in TERMOS_DE_PROMESSA:
        assert termo not in normalizado, termo


def test_todo_texto_formatado_traz_o_aviso_de_simulacao() -> None:
    for perfil in GRADE[::97]:
        assert explicar(POLITICA_V1.decidir(perfil)).formatar().endswith(AVISO)


# --- formatação e documentação -----------------------------------------------


def test_formatar_monta_resumo_motivos_orientacoes_e_aviso() -> None:
    texto = explicar(POLITICA_V1.decidir(PERFIL_CAIO_FICTICIO)).formatar()

    assert texto.splitlines() == [
        "A simulação indicou que o caso precisa de revisão manual.",
        "",
        "Motivos principais:",
        "- A pontuação simulada ficou numa faixa intermediária.",
        "",
        "O que mudaria o cenário hipotético:",
        f"- {TEXTOS_V1['REV-01'].orientacao}",
        "",
        f"Política 1.0.0. {AVISO}",
    ]


def test_formatar_omite_bloco_de_orientacao_quando_nao_ha() -> None:
    texto = explicar(POLITICA_V1.decidir(PERFIL_ANA_FICTICIA)).formatar()

    assert "O que mudaria" not in texto


def test_readme_documenta_os_tres_resultados_com_a_saida_real() -> None:
    secao = README.read_text(encoding="utf-8").split("## Explicação", 1)[1]
    secao = secao.split("\n## ", 1)[0]
    exemplos = re.findall(r"```text\n(.*?)\n```", secao, flags=re.S)

    esperados = [
        explicar(POLITICA_V1.decidir(perfil)).formatar()
        for perfil in (PERFIL_ANA_FICTICIA, PERFIL_CAIO_FICTICIO, PERFIL_BRUNO_FICTICIO)
    ]
    assert exemplos == esperados
