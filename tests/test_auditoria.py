"""Testes da trilha de auditoria. Identificadores, perfis e versões são fictícios."""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from credit_policy.application.auditoria import Reexecucao, ServicoAuditoria
from credit_policy.domain.auditoria import CHAVES_DO_REGISTRO, RegistroAuditoria, divergencias
from credit_policy.domain.explicacao import TEXTOS_V1, TextoRegra
from credit_policy.domain.politica import (
    POLITICA_V1,
    CatalogoPoliticas,
    PoliticaNaoEncontradaError,
    PoliticaVersao,
    RegraAcionada,
    RegraFaixaScore,
    ResultadoDecisao,
)
from credit_policy.domain.score import VARIAVEIS, FaixaScore, PerfilFicticio, ValidacaoError
from credit_policy.domain.simulacao import gerar_carteira
from credit_policy.infrastructure.memoria import RelogioSistema, RepositorioAuditoriaEmMemoria

APROVADO = ResultadoDecisao.APROVADO
REVISAO = ResultadoDecisao.REVISAO_MANUAL
RECUSADO = ResultadoDecisao.RECUSADO

INICIO = datetime(2026, 1, 15, 12, 0, tzinfo=UTC)

ENTRADAS_CAIO: dict[str, object] = {
    "renda_mensal_centavos": 250_000,
    "comprometimento_percentual": 40,
    "atrasos_simulados_12_meses": 1,
    "tempo_relacionamento_meses": 12,
}
ENTRADAS_BRUNO: dict[str, object] = {
    "renda_mensal_centavos": 150_000,
    "comprometimento_percentual": 80,
    "atrasos_simulados_12_meses": 5,
    "tempo_relacionamento_meses": 3,
}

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
TEXTOS_V2: dict[str, TextoRegra] = {
    "REC-01": TEXTOS_V1["REC-01"],
    "APR-01": TextoRegra("A pontuação simulada ficou numa faixa média ou alta.", None),
}

TERMOS_SENSIVEIS = (
    "nome",
    "cpf",
    "idade",
    "sexo",
    "genero",
    "raca",
    "etnia",
    "religiao",
    "endereco",
    "cep",
    "telefone",
    "email",
    "nascimento",
    "estado_civil",
)


class RelogioFixo:
    """Avança um minuto a cada leitura, para distinguir registros no tempo."""

    def __init__(self, inicio: datetime = INICIO) -> None:
        self._proximo = inicio

    def agora(self) -> datetime:
        momento = self._proximo
        self._proximo += timedelta(minutes=1)
        return momento


def _servico(
    catalogo: CatalogoPoliticas | None = None,
    textos: dict[str, dict[str, TextoRegra]] | None = None,
) -> tuple[ServicoAuditoria, RepositorioAuditoriaEmMemoria]:
    repositorio = RepositorioAuditoriaEmMemoria()
    servico = ServicoAuditoria(
        catalogo or CatalogoPoliticas([POLITICA_V1]),
        repositorio,
        RelogioFixo(),
        textos or {"1.0.0": dict(TEXTOS_V1), "2.0.0": TEXTOS_V2},
    )
    return servico, repositorio


def _sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


# --- registro ----------------------------------------------------------------


def test_registro_guarda_entradas_score_versao_regras_resultado_motivos_e_momento() -> None:
    servico, _ = _servico()

    registro = servico.registrar("FICT-0001", ENTRADAS_CAIO, "1.0.0")

    assert registro == RegistroAuditoria(
        identificador="FICT-0001",
        momento=INICIO,
        versao_politica="1.0.0",
        entradas=PerfilFicticio(250_000, 40, 1, 12),
        score=560,
        faixa_score=FaixaScore.MEDIO,
        resultado=REVISAO,
        regras_acionadas=(RegraAcionada("REV-01", "score na faixa médio", REVISAO),),
        motivos=(TEXTOS_V1["REV-01"].motivo,),
    )


def test_historico_por_identificador_em_ordem_de_registro() -> None:
    servico, _ = _servico()
    primeiro = servico.registrar("FICT-0001", ENTRADAS_CAIO, "1.0.0")
    servico.registrar("FICT-0002", ENTRADAS_BRUNO, "1.0.0")
    segundo = servico.registrar("FICT-0001", ENTRADAS_BRUNO, "1.0.0")

    assert servico.historico("FICT-0001") == (primeiro, segundo)
    assert [r.momento for r in servico.historico("FICT-0001")] == [
        INICIO,
        INICIO + timedelta(minutes=2),
    ]


def test_historico_de_identificador_desconhecido_e_vazio() -> None:
    servico, _ = _servico()

    assert servico.historico("FICT-9999") == ()


def test_entrada_invalida_nao_gera_registro() -> None:
    servico, repositorio = _servico()

    with pytest.raises(ValidacaoError, match="comprometimento_percentual: ausente"):
        servico.registrar("FICT-0001", {"renda_mensal_centavos": 1}, "1.0.0")

    assert repositorio.linhas() == ()


def test_versao_inexistente_nao_gera_registro() -> None:
    servico, repositorio = _servico()

    with pytest.raises(PoliticaNaoEncontradaError):
        servico.registrar("FICT-0001", ENTRADAS_CAIO, "9.9.9")

    assert repositorio.linhas() == ()


@pytest.mark.parametrize("identificador", ["Maria", "123.456.789-00", "FICT-", "fict-1", ""])
def test_identificador_fora_do_padrao_sintetico_e_rejeitado(identificador: str) -> None:
    servico, repositorio = _servico()

    with pytest.raises(ValidacaoError, match="padrão sintético"):
        servico.registrar(identificador, ENTRADAS_CAIO, "1.0.0")

    assert repositorio.linhas() == ()


@pytest.mark.parametrize(
    "momento",
    [
        datetime(2026, 1, 15, 12, 0),
        datetime(2026, 1, 15, 9, 0, tzinfo=timezone(timedelta(hours=-3))),
    ],
)
def test_momento_precisa_estar_em_utc(momento: datetime) -> None:
    servico, _ = _servico()
    registro = servico.registrar("FICT-0001", ENTRADAS_CAIO, "1.0.0")

    with pytest.raises(ValidacaoError, match="momento: precisa estar em UTC"):
        RegistroAuditoria(**{**registro.__dict__, "momento": momento})


# --- reexecução --------------------------------------------------------------


def test_reexecutar_o_registro_reproduz_o_mesmo_resultado() -> None:
    servico, _ = _servico()
    registro = servico.registrar("FICT-0001", ENTRADAS_BRUNO, "1.0.0")

    reexecucao = servico.reexecutar(registro)

    assert reexecucao == Reexecucao(registro, ())
    assert reexecucao.reproduzido


def test_reexecutar_nao_grava_na_trilha() -> None:
    servico, repositorio = _servico()
    registro = servico.registrar("FICT-0001", ENTRADAS_BRUNO, "1.0.0")

    servico.reexecutar(registro)

    assert len(repositorio.linhas()) == 1


def test_reexecucao_reproduz_toda_uma_carteira_a_partir_do_log() -> None:
    servico, repositorio = _servico()
    for item in gerar_carteira(5, 200):
        entradas = {v.nome: getattr(item.perfil, v.nome) for v in VARIAVEIS}
        servico.registrar(item.identificador, entradas, "1.0.0")

    restaurados = [RegistroAuditoria.de_json(linha) for linha in repositorio.linhas()]

    assert len(restaurados) == 200
    assert all(servico.reexecutar(r).reproduzido for r in restaurados)


def test_nova_versao_da_politica_nao_muda_registros_historicos() -> None:
    catalogo = CatalogoPoliticas([POLITICA_V1])
    servico, repositorio = _servico(catalogo)
    historico = servico.registrar("FICT-0001", ENTRADAS_CAIO, "1.0.0")
    linhas_antes = repositorio.linhas()

    catalogo.registrar(POLITICA_V2_FICTICIA)
    novo = servico.registrar("FICT-0001", ENTRADAS_CAIO, "2.0.0")

    assert repositorio.linhas()[:1] == linhas_antes
    assert servico.historico("FICT-0001") == (historico, novo)
    assert historico.resultado is REVISAO
    assert novo.resultado is APROVADO
    assert servico.reexecutar(historico).reproduzido
    assert servico.reexecutar(novo).reproduzido


def test_politica_adulterada_sob_a_mesma_versao_aparece_como_divergencia() -> None:
    servico, _ = _servico()
    registro = servico.registrar("FICT-0001", ENTRADAS_CAIO, "1.0.0")
    adulterada = PoliticaVersao("1.0.0", POLITICA_V2_FICTICIA.regras, REVISAO)
    textos = {"1.0.0": TEXTOS_V2}
    servico_adulterado, _ = _servico(CatalogoPoliticas([adulterada]), textos)

    reexecucao = servico_adulterado.reexecutar(registro)

    assert not reexecucao.reproduzido
    assert reexecucao.divergencias == (
        "resultado: registrado <ResultadoDecisao.REVISAO_MANUAL: 'revisão manual'>, "
        "reexecutado <ResultadoDecisao.APROVADO: 'aprovado'>",
        "regras_acionadas: diferentes das registradas",
        "motivos: diferentes dos registrados",
    )


def test_divergencia_de_score_e_faixa_e_apontada() -> None:
    servico, _ = _servico()
    registro = servico.registrar("FICT-0001", ENTRADAS_CAIO, "1.0.0")
    alterado = RegistroAuditoria(
        **{**registro.__dict__, "score": 900, "faixa_score": FaixaScore.EXCELENTE}
    )

    assert [d.split(":")[0] for d in divergencias(alterado, registro)] == ["score", "faixa_score"]


# --- log ---------------------------------------------------------------------


def test_json_ida_e_volta_preserva_o_registro() -> None:
    servico, _ = _servico()
    registro = servico.registrar("FICT-0001", ENTRADAS_BRUNO, "1.0.0")

    assert RegistroAuditoria.de_json(registro.para_json()) == registro


def test_linha_de_log_tem_so_as_chaves_esperadas_e_momento_iso_utc() -> None:
    servico, repositorio = _servico()
    servico.registrar("FICT-0001", ENTRADAS_CAIO, "1.0.0")

    dados = json.loads(repositorio.linhas()[0])

    assert set(dados) == CHAVES_DO_REGISTRO
    assert set(dados["entradas"]) == {v.nome for v in VARIAVEIS}
    assert all(isinstance(valor, int) for valor in dados["entradas"].values())
    assert dados["momento"] == "2026-01-15T12:00:00Z"


def test_log_nao_contem_variaveis_sensiveis_nem_identificador_real() -> None:
    servico, repositorio = _servico()
    for item in gerar_carteira(9, 50):
        entradas = {v.nome: getattr(item.perfil, v.nome) for v in VARIAVEIS}
        servico.registrar(item.identificador, entradas, "1.0.0")

    for linha in repositorio.linhas():
        dados = json.loads(linha)
        assert re.fullmatch(r"FICT-\d+", dados["identificador"])
        chaves = _sem_acento(" ".join([*dados, *dados["entradas"]]))
        for termo in TERMOS_SENSIVEIS:
            assert not re.search(rf"(^|[ _]){termo}($|[ _])", chaves), termo


@pytest.mark.parametrize(
    ("linha", "mensagem"),
    [
        ("{", "ilegível"),
        ("[]", "chaves diferentes"),
        ('{"identificador": "FICT-1"}', "chaves diferentes"),
    ],
)
def test_linha_de_log_malformada_e_rejeitada(linha: str, mensagem: str) -> None:
    with pytest.raises(ValidacaoError, match=mensagem):
        RegistroAuditoria.de_json(linha)


def _linha_alterada(**alteracoes: object) -> str:
    servico, _ = _servico()
    dados = json.loads(servico.registrar("FICT-0001", ENTRADAS_CAIO, "1.0.0").para_json())
    dados.update(alteracoes)
    return json.dumps(dados)


@pytest.mark.parametrize(
    ("alteracoes", "mensagem"),
    [
        ({"resultado": "talvez"}, "ilegível"),
        ({"momento": "ontem"}, "ilegível"),
        ({"regras_acionadas": [{"codigo": "X"}]}, "ilegível"),
        ({"regras_acionadas": [1]}, "ilegível"),
        ({"entradas": {"renda_mensal_centavos": 1}}, "ausente"),
        ({"identificador": "Maria"}, "padrão sintético"),
        ({"entradas": None}, "ilegível"),
    ],
)
def test_campo_invalido_no_log_e_rejeitado(alteracoes: dict[str, object], mensagem: str) -> None:
    with pytest.raises(ValidacaoError, match=mensagem):
        RegistroAuditoria.de_json(_linha_alterada(**alteracoes))


# --- adapters ----------------------------------------------------------------


def test_relogio_do_sistema_devolve_utc() -> None:
    momento = RelogioSistema().agora()

    assert momento.utcoffset() == timedelta(0)


def test_repositorio_guarda_copia_serializada_e_imutavel() -> None:
    repositorio = RepositorioAuditoriaEmMemoria()
    servico = ServicoAuditoria(CatalogoPoliticas([POLITICA_V1]), repositorio, RelogioSistema())

    registro = servico.registrar("FICT-0001", ENTRADAS_CAIO, "1.0.0")

    assert repositorio.linhas() == (registro.para_json(),)
    assert repositorio.por_identificador("FICT-0001") == (registro,)


def test_readme_traz_uma_linha_de_log_real() -> None:
    servico, _ = _servico()
    linha = servico.registrar("FICT-0001", ENTRADAS_CAIO, "1.0.0").para_json()
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")

    assert f"```json\n{linha}\n```" in readme
