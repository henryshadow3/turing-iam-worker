"""Fixtures compartidas para los tests de B-SP8-7-I1-W2.

No hay BD de prueba disponible (el repo real usa PostgreSQL). Se arma un
engine SQLite en memoria con el mismo metadata de SQLModel (iam_models.py),
usando schema_translate_map para que el esquema "turing" se resuelva como
el esquema por defecto (SQLite no soporta esquemas con punto). Las pruebas
ejercitan el repositorio real (AccessRequestPostgresRepository) contra esas
tablas -- no son mocks de la lógica, solo de la base de datos subyacente.
"""
import sys
from pathlib import Path

import pytest
from sqlmodel import SQLModel, Session, create_engine

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import infrastructure.models.iam_models as models  # noqa: E402


class FakeSQLSessionManager:
    """Sustituye a infrastructure.database.session_manager.SQLSessionManager
    para los tests: misma interfaz (.session), pero sobre SQLite en memoria
    en vez de Postgres. Las acciones (application/actions/*) y el repo no
    distinguen una de la otra, solo usan `.session`.
    """

    def __init__(self, engine):
        self._engine = engine
        self._session = None

    @property
    def session(self):
        return self._session

    def __enter__(self):
        self._session = Session(self._engine)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            if exc_type is not None:
                self._session.rollback()
            else:
                self._session.commit()
        finally:
            self._session.close()
        return False


@pytest.fixture()
def engine():
    eng = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        execution_options={"schema_translate_map": {"turing": None}},
    )
    SQLModel.metadata.create_all(eng)
    return eng


@pytest.fixture()
def sql_session(engine):
    mgr = FakeSQLSessionManager(engine)
    with mgr as m:
        yield m


@pytest.fixture()
def m():
    return models
