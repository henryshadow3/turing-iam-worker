# B-SP8-7-I1-W2 · iam-worker: aprobar respeta suspensión y rol de tenant; lista solo para superadmin

Ver `specs/B-SP8-7-I1-bigminds-iam/design.md` §1.3 y §1.4 en `turing-api`
(rama `feature/B-SP8-7-I1-bigminds-iam`).

- [x] `approve`: si el usuario tiene `membership_suspensions.is_active_suspension = true`, devolver `Err("USER_MEMBERSHIP_SUSPENDED")` antes de cualquier escritura.
- [x] `approve`: con `application_id` y afiliación **activa** previa con otro rol, no cambiar `role_id` de la afiliación; resolver el rol de catálogo desde el rol pedido; respuesta con `membership_role_kept`.
- [x] `business.py`: `SUPERADMIN_READ_EVENTS = {"iam.request.list.in"}` evaluado con la regla de superadmin.
- [x] Pruebas unitarias (pytest, SQLite en memoria sobre el repositorio real) de los tres puntos + que una solicitud sin `application_id` se comporta igual.
- [x] Carpeta `specs/B-SP8-7-I1-bigminds-iam/` con README corto que enlaza a turing-api, y `specs/` en `.dockerignore`.
- [x] PR a `qa` ([#3](https://github.com/henryshadow3/turing-iam-worker/pull/3)).
