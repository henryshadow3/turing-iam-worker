# B-SP8-7-I1 · Aprobar papás de Bigminds desde Turing IAM

Spec completa (README, design, casos E2E) en `turing-api`, rama
`feature/B-SP8-7-I1-bigminds-iam`:
`specs/B-SP8-7-I1-bigminds-iam/{README,design}.md`.

Este repo implementa **W2** (ver `tasks.md` en esta carpeta): `approve`
respeta la suspensión global de membresía y no pisa el rol de tenant ya
afiliado; `iam.request.list.in` exige superadmin de plataforma.
