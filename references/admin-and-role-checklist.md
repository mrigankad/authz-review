# Admin and role checklist

## Role model questions

Answer these before the table is filled. A role model that cannot answer them is a finding in itself.

1. What roles exist, and is the list in code or in the database?
2. Where does a role come from: a verified token claim, a database lookup on each request, or a session field set at login?
3. Can a user change their own role through any route, including profile updates and invite flows?
4. Are roles scoped to a tenant, or global? A "support" role that is global reads every tenant.
5. What happens when a role is removed: is the change visible on the next request, or does a cached token keep the old rights until it expires?
6. Is there a service role (a job, a bot, an integration), and does it have an owner and a scope?

## Admin path checks

For each route under an admin prefix or in an admin module:

- The router that mounts it applies an admin check. Cite the mount line.
- The check runs on the server, on each request, not only at login.
- The check reads the role from the verified identity, not from a header, a cookie or a body field.
- The check denies by default: a new admin route without a permission class is refused.
- Admin actions write an audit record with actor id, target id, action and time.
- Admin routes are not reachable through a public router, a proxy path or a wildcard.
- Impersonation, if any, is an admin action with its own audit record and a time limit.
- Bulk admin actions (export all users, reset all passwords) require a second check, such as a confirmation token or a second approver.

## Test matrix

Write the expected status for each caller and each route family. The reproducer for a FAIL uses one cell of this matrix.

| Caller | Own object | Another user's object | Another tenant's object | Admin route | List route |
|--------|-----------|----------------------|------------------------|-------------|-----------|
| No token | 401 | 401 | 401 | 401 | 401 |
| Valid user, own tenant | 200 | 404 | 404 | 403 | 200, own rows only |
| Valid user, other tenant | 404 | 404 | 404 | 403 | 200, other tenant's rows only |
| Support role, own tenant | 200 | 200 (read only) | 404 | 403 | 200, own tenant |
| Staff admin | 200 | 200 | 200, audited | 200, audited | 200, audited |
| Expired token | 401 | 401 | 401 | 401 | 401 |

Notes on the matrix:
- 404 for another user's object avoids confirming that the id exists. Use the same code on every owner-checked route.
- A list route returns only the caller's rows. A list route that returns a count of foreign rows is a leak.
- Read-only support access needs its own row. Writes by support on another user's object need a separate check that the matrix does not allow by default.

## Reading the code for roles

- Find the one function that turns a token into a user and role. Every route should depend on it. A second parser is a finding until it is removed.
- Check the default permission. A framework default of "any authenticated user" is fine only if every route then adds the role check it needs.
- Look for `if user.is_staff` or `if user.role == "admin"` inside a handler. These are fine when the value comes from the verified identity, and a finding when it comes from the request.
- Look at middleware order. A role check that runs before the authentication middleware sees no user.
- Look at error handling. An exception inside the permission check that returns `True` is a fail-open path.

## Evidence for each role row

A PASS for a `role` row cites the function that checks the role and the decorator or call that applies it to the route. A FAIL cites the handler line where the role is missing or read from the request, plus the reproducer with the observed status against the matrix expectation.
