"""Portas da camada de aplicação: tudo que vem de fora entra por aqui."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from credit_policy.domain.auditoria import RegistroAuditoria


class Relogio(Protocol):
    def agora(self) -> datetime: ...


class RepositorioAuditoria(Protocol):
    """Trilha só de acréscimo: registros nunca são alterados nem removidos."""

    def adicionar(self, registro: RegistroAuditoria) -> None: ...

    def por_identificador(self, identificador: str) -> tuple[RegistroAuditoria, ...]: ...
