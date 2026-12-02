"""B-SP8-7-I1-W2: iam.request.list.in exige superadmin (criterio 7)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from application.business import business_logic, SUPERADMIN_READ_EVENTS  # noqa: E402


class _FakeContainer:
    """No se llega a usar: la acción debe rechazarse antes de ejecutar."""
    def create_sql_session_manager(self):
        raise AssertionError("no debería ejecutar la acción sin superadmin")


def test_request_list_requires_superadmin_rejects_non_superadmin():
    assert "iam.request.list.in" in SUPERADMIN_READ_EVENTS
    context = {"event": "iam.request.list.in", "user_id": "u1", "platform_role": "user"}
    result = business_logic({}, context, _FakeContainer())
    assert result["error"] == "FORBIDDEN_REQUIRES_SUPERADMIN"
    assert result["response"] is None


def test_request_list_requires_superadmin_rejects_tenant_admin():
    """Ser admin de un tenant (context['role']) no alcanza -- solo superadmin
    de PLATAFORMA (context['platform_role'])."""
    context = {
        "event": "iam.request.list.in", "user_id": "u1",
        "role": "administrador", "tenant_id": "t1", "platform_role": "user",
    }
    result = business_logic({}, context, _FakeContainer())
    assert result["error"] == "FORBIDDEN_REQUIRES_SUPERADMIN"


def test_other_iam_list_events_unaffected():
    """Las demás lecturas iam.*.list.in NO deben quedar en el conjunto
    cerrado -- regresión explícita para no ampliar el alcance sin querer."""
    assert "iam.user.list.in" not in SUPERADMIN_READ_EVENTS
    assert "iam.membership.list.in" not in SUPERADMIN_READ_EVENTS
    assert "iam.role.list.in" not in SUPERADMIN_READ_EVENTS
