"""B-SP8-7-I1-W2: pruebas unitarias de approve() (suspensión global, rol de
tenant conservado) y de SUPERADMIN_READ_EVENTS en business.py.

Usa SQLite en memoria (ver conftest.py) con el repositorio real -- no se
mockea la lógica de negocio, solo la base de datos subyacente.
"""
import uuid
from datetime import datetime, timezone

import pytest
from sqlmodel import select

from infrastructure.repositories.access_request_postgres_repository import (
    AccessRequestPostgresRepository,
)
from result import Ok, Err


# IDs deterministas de catálogo (no son los reales de producción; solo
# necesitan ser consistentes dentro del test).
BIGMINDS_APP_ID = uuid.UUID("61d55eb3-9abf-59a8-9dd9-ad2052436f0e")
TENANT_ID = uuid.uuid4()


def _seed_tenant_app_roles(session, m):
    """Crea Tenant, roles de tenant (padre, terapeuta) y el rol de catálogo
    bigminds:padre habilitado para el tenant -- el escenario mínimo que usa
    _plan_application_access."""
    tenant = m.Tenant(id=TENANT_ID, slug="brilliant-therapy", name="Brilliant Therapy",
                       redirect_url="https://example.test")
    session.add(tenant)

    role_padre = m.Role(id=uuid.uuid4(), tenant_id=TENANT_ID, name="padre")
    role_terapeuta = m.Role(id=uuid.uuid4(), tenant_id=TENANT_ID, name="terapeuta")
    session.add(role_padre)
    session.add(role_terapeuta)

    app = m.Application(id=BIGMINDS_APP_ID, slug="bigminds", name="BigMinds")
    session.add(app)
    session.flush()

    tenant_app = m.TenantApplication(id=uuid.uuid4(), tenant_id=TENANT_ID, application_id=app.id)
    session.add(tenant_app)

    catalog_role_padre = m.Role(
        id=uuid.uuid4(), tenant_id=None, application_id=app.id, name="padre",
    )
    session.add(catalog_role_padre)
    session.flush()

    return {
        "tenant": tenant,
        "role_padre": role_padre,
        "role_terapeuta": role_terapeuta,
        "app": app,
        "tenant_app": tenant_app,
        "catalog_role_padre": catalog_role_padre,
    }


def _make_request(session, m, user_id, application_id=None, requested_role_id=None):
    req = m.AccessRequest(
        id=uuid.uuid4(),
        user_id=user_id,
        tenant_id=TENANT_ID,
        requested_role_id=requested_role_id,
        application_id=application_id,
        status="pending",
    )
    session.add(req)
    session.flush()
    return req


# ---------------------------------------------------------------------------
# Criterio 6: suspensión global bloquea approve() sin escribir nada.
# ---------------------------------------------------------------------------

def test_approve_blocked_by_active_suspension(sql_session, m):
    session = sql_session.session
    seed = _seed_tenant_app_roles(session, m)
    user_id = uuid.uuid4()
    session.add(m.User(id=user_id, email="papa@test.com", password_hash="x", full_name="Papa"))
    session.flush()

    session.add(m.MembershipSuspension(
        user_id=user_id, table_name="user_memberships", row_id=uuid.uuid4(),
        is_active_suspension=True,
    ))
    session.flush()

    req = _make_request(session, m, user_id, requested_role_id=seed["role_padre"].id)

    repo = AccessRequestPostgresRepository(sql_session=sql_session)
    result = repo.approve(str(req.id), None, None)

    assert isinstance(result, Err)
    assert result.err_value == "USER_MEMBERSHIP_SUSPENDED"

    # Nada debió escribirse: la solicitud sigue pending, sin membresía nueva.
    session.refresh(req)
    assert req.status == "pending"
    memberships = session.exec(
        select(m.UserMembership).where(m.UserMembership.user_id == user_id)
    ).all()
    assert memberships == []


def test_approve_ignores_inactive_suspension(sql_session, m):
    """Una suspensión ya restaurada (is_active_suspension=False) no bloquea."""
    session = sql_session.session
    seed = _seed_tenant_app_roles(session, m)
    user_id = uuid.uuid4()
    session.add(m.User(id=user_id, email="papa2@test.com", password_hash="x", full_name="Papa2"))
    session.flush()

    session.add(m.MembershipSuspension(
        user_id=user_id, table_name="user_memberships", row_id=uuid.uuid4(),
        is_active_suspension=False, restored_at=datetime.now(timezone.utc),
    ))
    session.flush()

    req = _make_request(session, m, user_id, requested_role_id=seed["role_padre"].id)
    repo = AccessRequestPostgresRepository(sql_session=sql_session)
    result = repo.approve(str(req.id), None, None)

    assert isinstance(result, Ok)
    assert result.ok_value["status"] == "approved"


# ---------------------------------------------------------------------------
# Criterio 5: no pisar el rol de tenant cuando ya hay afiliación activa.
# ---------------------------------------------------------------------------

def test_approve_keeps_tenant_role_when_already_affiliated_with_app_request(sql_session, m):
    session = sql_session.session
    seed = _seed_tenant_app_roles(session, m)
    user_id = uuid.uuid4()
    session.add(m.User(id=user_id, email="terapeuta@test.com", password_hash="x", full_name="T"))
    session.flush()

    # Ya afiliado como terapeuta (activo) en el tenant.
    existing_membership = m.UserMembership(
        user_id=user_id, tenant_id=TENANT_ID, role_id=seed["role_terapeuta"].id, is_active=True,
    )
    session.add(existing_membership)
    session.flush()

    # Pide acceso a bigminds como "padre".
    req = _make_request(
        session, m, user_id,
        application_id=seed["app"].id,
        requested_role_id=seed["role_padre"].id,
    )

    repo = AccessRequestPostgresRepository(sql_session=sql_session)
    result = repo.approve(str(req.id), None, None)

    assert isinstance(result, Ok), result
    payload = result.ok_value
    assert payload["membership_role_kept"] is True
    assert payload["application_access"]["granted"] is True

    session.refresh(existing_membership)
    assert existing_membership.role_id == seed["role_terapeuta"].id  # no se pisó

    app_membership = session.exec(
        select(m.ApplicationMembership).where(m.ApplicationMembership.user_id == user_id)
    ).first()
    assert app_membership is not None
    assert app_membership.role_id == seed["catalog_role_padre"].id


def test_approve_sets_tenant_role_when_no_prior_membership(sql_session, m):
    """Sin afiliación previa, se comporta como antes: se crea con el rol pedido."""
    session = sql_session.session
    seed = _seed_tenant_app_roles(session, m)
    user_id = uuid.uuid4()
    session.add(m.User(id=user_id, email="nuevo@test.com", password_hash="x", full_name="N"))
    session.flush()

    req = _make_request(
        session, m, user_id,
        application_id=seed["app"].id,
        requested_role_id=seed["role_padre"].id,
    )

    repo = AccessRequestPostgresRepository(sql_session=sql_session)
    result = repo.approve(str(req.id), None, None)

    assert isinstance(result, Ok), result
    assert result.ok_value["membership_role_kept"] is False

    membership = session.exec(
        select(m.UserMembership).where(m.UserMembership.user_id == user_id)
    ).first()
    assert membership.role_id == seed["role_padre"].id
    assert membership.is_active is True


def test_approve_without_application_id_behaves_as_before(sql_session, m):
    """Solicitud sin application_id (p. ej. intent=brilliant): comportamiento
    histórico intacto, membership_role_kept siempre False."""
    session = sql_session.session
    seed = _seed_tenant_app_roles(session, m)
    user_id = uuid.uuid4()
    session.add(m.User(id=user_id, email="terapeuta2@test.com", password_hash="x", full_name="T2"))
    session.flush()

    existing_membership = m.UserMembership(
        user_id=user_id, tenant_id=TENANT_ID, role_id=seed["role_terapeuta"].id, is_active=True,
    )
    session.add(existing_membership)
    session.flush()

    # Re-aprobación sin application_id con un rol distinto -- debe pisar el
    # rol como siempre (comportamiento histórico, sin application_id).
    req = _make_request(session, m, user_id, requested_role_id=seed["role_padre"].id)
    repo = AccessRequestPostgresRepository(sql_session=sql_session)
    result = repo.approve(str(req.id), None, None)

    assert isinstance(result, Ok), result
    assert result.ok_value["membership_role_kept"] is False
    session.refresh(existing_membership)
    assert existing_membership.role_id == seed["role_padre"].id  # se pisó, como antes
