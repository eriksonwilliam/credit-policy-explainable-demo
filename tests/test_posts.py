"""Os posts precisam continuar fiéis ao código que descrevem."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from credit_policy.domain.explicacao import explicar
from credit_policy.domain.politica import POLITICA_V1
from credit_policy.domain.score import PerfilFicticio, calcular_score

RAIZ = Path(__file__).resolve().parents[1]
POSTS = RAIZ / "docs" / "posts"
REPOSITORIO = "https://github.com/eriksonwilliam/credit-policy-explainable-demo"

ISSUE_E_CODIGO = {
    "01-score-simplificado.md": (1, "src/credit_policy/domain/score.py"),
    "02-motivos-em-linguagem-clara.md": (3, "src/credit_policy/domain/explicacao.py"),
    "03-simulacao-com-carteira-ficticia.md": (4, "src/credit_policy/domain/simulacao.py"),
}


def _ler(nome: str) -> str:
    return (POSTS / nome).read_text(encoding="utf-8")


def _blocos_de_texto(conteudo: str) -> list[str]:
    return re.findall(r"```text\n(.*?)\n```", conteudo, flags=re.S)


def test_existem_exatamente_os_tres_posts_do_escopo() -> None:
    assert sorted(p.name for p in POSTS.glob("*.md")) == sorted(ISSUE_E_CODIGO)


@pytest.mark.parametrize("nome", sorted(ISSUE_E_CODIGO))
def test_post_linka_issue_e_codigo_correspondentes(nome: str) -> None:
    issue, codigo = ISSUE_E_CODIGO[nome]
    conteudo = _ler(nome)

    assert f"{REPOSITORIO}/issues/{issue})" in conteudo
    assert f"](../../{codigo})" in conteudo


@pytest.mark.parametrize("nome", sorted(ISSUE_E_CODIGO))
def test_links_relativos_apontam_para_arquivos_existentes(nome: str) -> None:
    alvos = re.findall(r"\]\((\.\./[^)#]+)", _ler(nome))

    assert alvos
    for alvo in alvos:
        assert (POSTS / alvo).resolve().is_file(), alvo


@pytest.mark.parametrize("nome", sorted(ISSUE_E_CODIGO))
def test_carater_educacional_e_limitacoes_estao_explicitos(nome: str) -> None:
    conteudo = _ler(nome)

    assert conteudo.splitlines()[2].startswith("> Nota técnica educacional.")
    assert "fictíci" in conteudo.splitlines()[2]
    assert "\n## Limitações\n" in conteudo


def test_readme_indexa_os_tres_posts() -> None:
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")

    for nome in ISSUE_E_CODIGO:
        assert f"](docs/posts/{nome})" in readme


def test_exemplo_do_post_de_score_e_a_saida_real() -> None:
    real = calcular_score(PerfilFicticio(650_000, 25, 0, 48)).detalhar()

    assert _blocos_de_texto(_ler("01-score-simplificado.md")) == [real]


def test_degrau_citado_no_post_de_score_existe() -> None:
    abaixo = POLITICA_V1.decidir(PerfilFicticio(499_999, 40, 1, 12))
    acima = POLITICA_V1.decidir(PerfilFicticio(500_000, 40, 1, 12))

    assert (abaixo.score, abaixo.resultado.value) == (560, "revisão manual")
    assert (acima.score, acima.resultado.value) == (640, "aprovado")


def test_exemplo_do_post_de_motivos_e_a_saida_real() -> None:
    decisao = POLITICA_V1.decidir(PerfilFicticio(1_000_000, 75, 0, 60))

    assert decisao.score == 750
    assert [r.codigo for r in decisao.regras_acionadas] == ["REC-02", "REV-02", "APR-01"]
    assert _blocos_de_texto(_ler("02-motivos-em-linguagem-clara.md")) == [
        explicar(decisao).formatar()
    ]


def test_tabelas_do_post_de_simulacao_estao_na_saida_real() -> None:
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    exemplo = readme.split("<!-- exemplo-simulacao:inicio -->\n", 1)[1]
    exemplo = exemplo.split("\n<!-- exemplo-simulacao:fim -->", 1)[0]
    tabelas = re.findall(
        r"(\| Resultado \|.*?|\| Mudança de resultado \|.*?)(?:\n\n|$)", exemplo, re.S
    )

    conteudo = _ler("03-simulacao-com-carteira-ficticia.md")
    assert len(tabelas) == 2
    for tabela in tabelas:
        assert tabela in conteudo
