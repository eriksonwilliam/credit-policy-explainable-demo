"""Caso de uso: decidir, explicar e registrar; consultar e reexecutar a trilha."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from credit_policy.application.ports import Relogio, RepositorioAuditoria
from credit_policy.domain.auditoria import RegistroAuditoria, criar_registro, divergencias
from credit_policy.domain.explicacao import TEXTOS_POR_VERSAO, TextoRegra, explicar
from credit_policy.domain.politica import CatalogoPoliticas
from credit_policy.domain.score import PerfilFicticio


@dataclass(frozen=True)
class Reexecucao:
    registro: RegistroAuditoria
    divergencias: tuple[str, ...]

    @property
    def reproduzido(self) -> bool:
        return not self.divergencias


class ServicoAuditoria:
    def __init__(
        self,
        catalogo: CatalogoPoliticas,
        repositorio: RepositorioAuditoria,
        relogio: Relogio,
        textos_por_versao: Mapping[str, Mapping[str, TextoRegra]] = TEXTOS_POR_VERSAO,
    ) -> None:
        self._catalogo = catalogo
        self._repositorio = repositorio
        self._relogio = relogio
        self._textos = textos_por_versao

    def registrar(
        self, identificador: str, entradas: Mapping[str, object], versao: str
    ) -> RegistroAuditoria:
        perfil = PerfilFicticio.de_entradas(entradas)
        registro = self._calcular(identificador, perfil, versao)
        self._repositorio.adicionar(registro)
        return registro

    def historico(self, identificador: str) -> tuple[RegistroAuditoria, ...]:
        return self._repositorio.por_identificador(identificador)

    def reexecutar(self, registro: RegistroAuditoria) -> Reexecucao:
        """Recalcula com a versão registrada, sem gravar nada na trilha."""
        refeito = self._calcular(
            registro.identificador, registro.entradas, registro.versao_politica
        )
        return Reexecucao(registro, divergencias(registro, refeito))

    def _calcular(
        self, identificador: str, perfil: PerfilFicticio, versao: str
    ) -> RegistroAuditoria:
        decisao = self._catalogo.obter(versao).decidir(perfil)
        explicacao = explicar(decisao, self._textos)
        return criar_registro(identificador, perfil, decisao, explicacao, self._relogio.agora())
