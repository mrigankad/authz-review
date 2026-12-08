# Authorization review: order service

## Scope gate
- Repository: `order-service`, FastAPI 0.110, commit `4c1e9a7` on `main`.
- Enumeration: `rg -n "@(app|router)\.(get|post|put|patch|delete)\(" app/` returned 12 lines, saved to `review/routes.txt`. Table has 12 endpoints.
- Endpoint: every HTTP route in `app/`. Webhook receiver and nightly export job are included as entry points.
- Out of scope: the admin console front end, the database policy migrations (read for tenant rows only).

## Auth layer
- Identity: `get_current_user` at `app/auth/deps.py:14` verifies the bearer token signature and expiry, then returns a user with `account_id` and `roles`.
- Default: the router is built with `dependencies=[Depends(get_current_user)]` at `app/main.py:22`, so the default is deny. Public routes opt out with `public=True` at `app/main.py:31`.
- Role check: `require_role` at `app/auth/roles.py:8` reads `roles` from the verified user.

## Authorization table
| Endpoint | Rule | Evidence | Status |
|----------|------|----------|--------|
| GET /health | authn | app/main.py:31 | PASS |
| GET /orders | authn | app/orders/routes.py:18 | PASS |
| GET /orders | tenant | app/orders/routes.py:20 | PASS |
| GET /orders/{id} | authn | app/orders/routes.py:41 | PASS |
| GET /orders/{id} | owner | app/orders/routes.py:44 | PASS |
| PATCH /orders/{id} | authn | app/orders/routes.py:58 | PASS |
| PATCH /orders/{id} | owner | app/orders/service.py:77 | PASS |
| PATCH /orders/{id} | role | app/auth/roles.py:8 | PASS |
| GET /orders/export | authn | app/exports/routes.py:12 | PASS |
| GET /orders/export | tenant | app/exports/routes.py:15 | FAIL |
| POST /webhooks/payments | authn | app/hooks/payments.py:17 | PASS |
| GET /admin/refunds | authn | app/admin/routes.py:9 | PASS |
| GET /admin/refunds | admin | app/admin/routes.py:6 | PASS |
| POST /admin/impersonate/{user_id} | authn | app/admin/routes.py:33 | PASS |
| POST /admin/impersonate/{user_id} | admin | app/admin/routes.py:6 | PASS |
| POST /admin/impersonate/{user_id} | owner | app/admin/routes.py:36 | UNVERIFIED |
| GET /reports/{tenant}/summary | authn | app/reports/routes.py:10 | PASS |
| GET /reports/{tenant}/summary | tenant | app/reports/routes.py:14 | PASS |
| GET /reports/{tenant}/summary | owner | app/reports/routes.py:16 | PASS |

## Findings

### F1 export ignores the tenant filter
- Endpoint: `GET /orders/export`, rule `tenant`.
- Location: `app/exports/routes.py:15`, the query is built from `Order.query.filter(date_range)` with no account filter.
- Reproduce: `curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $TOKEN_B" "$BASE/orders/export?from=2026-01-01"` run with tenant B's token.
- Observed: `200`, the CSV contains rows with account A's ids.
- Expected: `200` with only tenant B's rows, or `403`.

## Not verified
- `POST /admin/impersonate/{user_id}`, rule `owner`: the impersonation target check depends on `app/admin/service.py`, which is in a separate package not in this checkout. Needed: the package source to finish.

## Test run
`pytest tests/ -q` reported 58 passed. The suite uses the owner token for every route, so it does not cover the cross-tenant export (F1) or the impersonation target check.

Status: DONE_WITH_CONCERNS
Reason: F1 (export tenant filter) is open. The impersonation owner row is UNVERIFIED until the admin package is provided.
