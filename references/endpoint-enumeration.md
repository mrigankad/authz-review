# Endpoint enumeration

The route list is the first artifact of the review. It must come from the code that mounts the routes. Documentation, API specs and front-end fetch calls are useful for cross-checking, but they miss routes and keep routes that were removed.

Run the search for the framework, save the output to a file in a scratch folder, and count the lines. Then compare the count with the router file: a route mounted through a loop, an include or a prefix is easy to miss.

## Common patterns

| Framework | Search (ripgrep) | Notes |
|-----------|------------------|-------|
| Express or Fastify | `rg -n "\.(get\|post\|put\|patch\|delete)\(\s*['\"]" src/` | Also search `router.use` and `app.use` for mounted routers. A router mounted with no guard protects nothing it does not check. |
| Next.js route handlers | `rg -n "export (async )?function (GET\|POST\|PUT\|PATCH\|DELETE)" app/ src/app/` | Each file is one path. Check `middleware.ts` for matcher rules. |
| FastAPI | `rg -n "@(app\|router)\.(get\|post\|put\|patch\|delete)\(" .` | Dependencies such as `Depends(get_current_user)` show the authn check. Look for `include_router` with a prefix. |
| Flask | `rg -n "@(app\|bp\|blueprint)\.route\(" .` | Check `before_request` hooks and blueprint-level guards. |
| Django | `rg -n "path\(\|re_path\(" --glob "urls.py"` | Read `DEFAULT_PERMISSION_CLASSES` in settings and each view's `permission_classes`. |
| Spring | `rg -n "@(Get\|Post\|Put\|Patch\|Delete\|Request)Mapping" src/` | Check `SecurityFilterChain` for `permitAll` and `authenticated` rules. |
| Rails | `bin/rails routes` (or read `config/routes.rb`) | `before_action` in the controller and `authenticate_user!`. |
| Go net/http or chi | `rg -n "\.(Get\|Post\|Put\|Patch\|Delete\|HandleFunc)\(" .` | Middleware groups in the router setup show the guard. |

## Cross-check steps

1. Count the route definitions from the search. Call this N.
2. Count the rows in the authorization table with a distinct endpoint. It must equal N, unless a route is removed by a feature flag. Write the flag name next to the endpoint.
3. Open the router file and read the mount points. Every mount point with a prefix is a row group. A mount with no guard at its level is a finding until each child route is checked.
4. Search the front end for fetch or axios calls. A call to a path the server does not define is a bug in the front end, and an endpoint the server defines but no client calls is a candidate for removal, not for trust.
5. Search for old versions: `/v1/`, `/legacy/`, `/internal/`, `/debug/`, `/graphql`. Each is an endpoint.

## Endpoint naming in the table

Write the method and the path template as the framework declares it: `GET /orders/{id}` for braces, `GET /orders/:id` for colons. Keep the same style across the table. The checker reads both forms as path parameters.

## Things that are easy to miss

- A catch-all route (`/*`, `/{path:path}`) that serves files or proxies requests.
- A static file or upload path that serves user files with no ownership check.
- GraphQL: each resolver is an endpoint. Check the root query and mutation types, and the field-level guards.
- Health, metrics and debug routes. Metrics routes often expose tenant names or internal hosts.
- Webhook receivers. Their authentication is a signature check, not a session, and must still be a row.
- Routes registered only in a test or development module that a production build includes by accident.

## Recording the result

Keep the raw search output in a file next to the review. Cite it in the scope gate, for example: "enumeration: `rg -n '@router\.(get|post)' app/` returned 31 lines, saved in `review/routes.txt`. Table has 31 endpoints."
