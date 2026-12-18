"""Adapters locais da demo: trilha em memória e relógio do sistema em UTC."""

from __future__ import annotations

from datetime import UTC, datetime

from credit_policy.domain.auditoria import RegistroAuditoria


class RepositorioAuditoriaEmMemoria:
    """Guarda cada registro como a linha JSON do log, para que nada o altere depois."""

    def __init__(self) -> None:
        self._linhas: list[str] = []

    def adicionar(self, registro: RegistroAuditoria) -> None:
        self._linhas.append(registro.para_json())

    def por_identificador(self, identificador: str) -> tuple[RegistroAuditoria, ...]:
        registros = (RegistroAuditoria.de_json(linha) for linha in self._linhas)
        return tuple(r for r in registros if r.identificador == identificador)

    def linhas(self) -> tuple[str, ...]:
        return tuple(self._linhas)


class RelogioSistema:
    def agora(self) -> datetime:
        return datetime.now(UTC)
