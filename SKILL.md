---
name: authz-review
description: |
  Reviews authorization in an API or codebase: every endpoint has an authentication check, object-level ownership (IDOR), server-side role checks, tenant isolation and admin paths.
  Produces a table of endpoint, rule, evidence (file:line) and status, backed by a reproducer for every failure. A checker validates the table as markdown or CSV.
  Defensive review only: it reads code and names the failing check, and does not attack live systems.
  Use when someone says "authz review", "check authorization", "IDOR check", "who can call this endpoint", "tenant isolation review", or asks whether a service enforces access rules.
metadata:
  version: "1.0.0"
---

# Authz review

## Why it exists
Broken access control is the most common serious flaw in web APIs. It rarely looks like a bug in review. The route works, the tests pass for the owner, and nobody asked what happens when a different user sends the same id. A list endpoint filters by tenant on the first page but not on the export. An admin route is mounted behind a menu that hides it. This skill turns authorization into a table: one row for each rule on each endpoint, with the line of code that enforces it or the proof that it does not.

The method has three parts:
- **Enumerate from the code.** The route list comes from the router, not from the docs, which are often stale.
- **Decide per rule.** Authentication, ownership, role, tenant and admin are separate questions. Each gets its own row.
- **Prove the fails.** A FAIL has a reproducer and the observed status against the expected one. A PASS has the line you read.

## Working rules
- Scope gate first: repository path, framework, branch and commit, the command used to enumerate routes, and what counts as an endpoint (HTTP routes, RPC methods, job entry points, webhook receivers).
- Every row has evidence. PASS and FAIL cite `path/to/file.ext:line` that you opened. A row you could not reach is UNVERIFIED with the reason.
- Client-side checks are never evidence. A hidden button or a route guard in the front end is not an authorization control.
- The rule vocabulary is fixed: `authn`, `owner`, `role`, `tenant`, `admin`. Do not invent new names.
- Do not change the code during the review. Fixes are a separate change, unless the user asks for both.
- A pass on the test suite is not a pass on the table. Tests usually use the owner's token, so they prove the happy path only.
- Write the table before the findings. Findings are the FAIL rows explained, so they cannot drift from the table.
- Read the code path to the data, not only the handler. The check may sit in a service, a repository or a database policy, and each of those is valid evidence if it runs first.

## How to work
1. **Scope gate.** Write the repository, framework, commit, endpoint definition, and the enumeration command. Stop and ask if the repository is not available or the framework is unknown.
2. **Enumerate routes.** Run the search for the framework in `references/endpoint-enumeration.md`. Record the count, and check it against the router file. A mismatch means a route is missing from the list.
3. **Map the auth layer.** Find the middleware, decorators or dependency that verifies identity, and whether the default is deny or allow. Cite it with file:line.
4. **Build the table.** For each endpoint, write an `authn` row. Add `owner` when the path has an id, `role` when the action is restricted, `tenant` when data is per tenant, and `admin` for admin paths.
5. **Decide each row.** Open the cited code. Write PASS if the check runs on the server before data is read or changed, FAIL if it does not, UNVERIFIED if the path cannot be reached.
6. **Reproduce each FAIL.** Write the request, for example `curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $USER_B" https://staging.example/orders/123`, the observed status, and the expected status.
7. **Check and fix the review.** Save `authz-review.md`, run `python -I scripts/check_authz_table.py authz-review.md --repo <repo path>`, correct every FAIL in the checker (bad evidence, missing rows, wrong status), and rerun until there are no FAILs and the score is at least 90.
8. **Return the table, the findings and the status line.**

## Output spec
A markdown file with these sections, in this order:
- `# Authorization review: <system name>`
- `## Scope gate`: repository, framework, commit, enumeration command, endpoint definition, count of endpoints.
- `## Auth layer`: the identity check, the default (deny or allow), with file:line.
- `## Authorization table`: columns Endpoint, Rule, Evidence, Status. One row per rule per endpoint.
- `## Findings`: one entry per FAIL, with the endpoint, the rule, the request, the observed status and the expected status.
- `## Not verified`: each UNVERIFIED row and the reason.
- `## Test run`: the command and its result, if the suite was run, and what it does not cover.
- A final line `Status: DONE`, `Status: DONE_WITH_CONCERNS` or `Status: BLOCKED`, with a `Reason:` line after it when the status is not DONE.

Example row: `| GET /orders/{id} | owner | services/orders/views.py:58 | FAIL |`

## 1. Enumerate from the router, not the docs
Before: "The API spec lists 18 endpoints."
After: "`rg -n "@router\.(get|post|put|patch|delete)" app/` finds 24. The spec is missing six. The table has 24 endpoints."

## 2. Every endpoint has an authentication row
Before: a table with no authn rows, because the endpoints are "obviously" protected.
After: "GET /health | authn | app/main.py:12 | PASS" with the note that the route is public by design.

## 3. Check ownership at query time
Before: "The handler requires login."
After: "`Order.objects.get(id=pk)` at `orders/views.py:61` has no owner filter. FAIL. Reproduce: user B reads user A's order id and gets 200."

## 4. Role checks run on the server, from the verified identity
Before: "The button is hidden for non-admins." (Not evidence.)
After: "`@require_role("support")` at `admin/views.py:14` reads the role from the verified token. PASS."

## 5. Tenant comes from the identity, never from the request
Before: "`tenant_id` is read from the query string and used in the filter."
After: "FAIL at `reports/views.py:40`. The filter uses `request.GET["tenant_id"]`. Reproduce: tenant A's token with tenant B's id returns rows."

## 6. Every list and export filters the same way as the single item
Before: "GET /orders/{id} checks owner." (The export route was not read.)
After: "GET /orders/export | owner | exports/views.py:22 | FAIL. The query has no owner filter, although the single-item route does."

## 7. Admin paths get their own router and their own check
Before: "Admin routes are under /admin, which is hidden from users."
After: "`/admin/*` is mounted at `app/urls.py:30` with `IsStaffAdmin` at `admin/permissions.py:9`. Each admin route is listed with an admin row."

## 8. Deny by default in the router
Before: "Routes are protected by decorators, as needed."
After: "The default permission class is `DenyAll` at `settings.py:112`. Routes that opt out are listed in the table as PASS with the opt-out line."

## 9. Background jobs and webhooks are endpoints too
Before: "Jobs run internally, so they are not in scope."
After: "The webhook receiver at `hooks/stripe.py:17` verifies the signature before any write. authn PASS. Owner row is not applicable: the event carries no user id."

## 10. Choose one response for another user's object and keep it
Before: 403 for one route and 404 for another, so the response reveals which ids exist.
After: "Foreign objects return 404 on every owner-checked route. Test `tests/test_authz.py:88` covers it."

## 11. Mark PASS only with a line you read
Before: "PASS: the framework handles it."
After: "PASS at `app/settings.py:44`, where `DEFAULT_PERMISSION` is `IsAuthenticated`. Object checks are still separate rows."

## 12. Mark UNVERIFIED when a path is not reached
Before: a row marked PASS because the tests call the endpoint with an owner token.
After: "UNVERIFIED. Reason: the export job runs from a scheduler config not in this repository. Needs the scheduler config to finish."

## 13. Reproduce every FAIL with a request
Before: "This looks like an IDOR."
After: "Reproduce: `curl -s -o /dev/null -w '%{http_code}' -H 'Authorization: Bearer $TOKEN_B' $BASE/orders/123`. Observed 200. Expected 404."

## 14. Keep the review separate from the fix
Before: the reviewer edits the filter and marks the row PASS.
After: the row stays FAIL in the review. The fix is a separate change, with its own test, and the review is rerun against it.

## Rows per endpoint
- A public route has one row, `authn`, marked PASS with the reason it is public.
- A route with an id in the path has an `authn` row and an `owner` row.
- A route that changes state for a role has an `authn` row and a `role` row.
- A route under a tenant scope has an `authn` row and a `tenant` row.
- A route under an admin prefix has an `authn` row and an `admin` row, and the admin row cites the router that mounts it.

## Questions to ask before reviewing
- Which identity does the caller hold, and where is it verified: the gateway, the framework, or the handler?
- Which fields in the request could name an owner, a tenant or a role, and does the server ever read them?
- Which objects are reachable by id, and which list views return several objects at once?
- Does any route run with more rights than the caller, such as a service account or a cached admin token?
- What does a foreign object look like to the caller: an error, an empty list, or the real data?

## Red flags in the code
- A check that only compares the user to a value in the request body, such as `if request.data["owner"] == user.id`.
- Authorization written in the template or the menu, with no matching check in the handler.
- `get_object_or_404(Model, pk=pk)` with no owner or tenant argument on a user-facing route.
- A bulk or export query that skips the filter used by the single-item query.
- `is_admin` read from a cookie, a header or a token claim the client can edit.
- A catch-all route or a wildcard mount that reaches handlers with no permission decorator.
- A permission class that returns True for `GET` or `OPTIONS` without a comment explaining why.

## When not to act
- The repository is not available, or only compiled artifacts are. Ask for source.
- The request is to test a live system the user does not operate, or to try to access data by guessing ids. Decline. Review the code and offer a test plan the owner can run on their own staging.
- The framework is unknown and no router can be found. Set BLOCKED and name the missing input.
- The endpoint count is over 300. Review the admin, tenant and export routes first, and list the rest as UNVERIFIED with a plan.

## What to return
- The file path of `authz-review.md`, the checker score, and each WARN kept with one sentence on why.
- The count of endpoints, the count of PASS, FAIL and UNVERIFIED rows, and the top FAILs by rule.
- The FAIL rows listed by endpoint and rule, each with its reproducer command.
- The status line on its own line, with a `Reason:` line when it is not DONE.

## References
- `references/endpoint-enumeration.md`: commands to list routes for common frameworks, and how to cross-check against the router file.
- `references/idor-and-tenant-patterns.md`: good and bad code shapes for ownership and tenant filters, with what the reviewer looks for.
- `references/admin-and-role-checklist.md`: role model questions, admin path checks and the test matrix with expected status codes.
- `scripts/check_authz_table.py`: validates the authorization table in markdown or CSV, with optional evidence checks against a repository. Samples are in `scripts/examples/`.
