<p align="center"><img src="assets/logo.png" width="88" alt="authz-review logo"></p>
<h1 align="center">authz-review</h1>
<p align="center">Reviews authorization endpoint by endpoint: auth checks, object ownership (IDOR), roles, tenant isolation, with file:line evidence.</p>
<p align="center"><a href="https://github.com/mrigankad/authz-review/releases"><img src="https://img.shields.io/github/v/release/mrigankad/authz-review?color=111111&label=release" alt="release"></a> <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-111111" alt="MIT"></a> <img src="https://img.shields.io/badge/python-3.8%2B-111111?logo=python&logoColor=white" alt="python"> <img src="https://img.shields.io/badge/Claude%20Code-skill-111111?logo=anthropic&logoColor=white" alt="Claude Code skill"></p>
<p align="center"><img src="assets/hero.png" alt="authz-review"></p>
## What it does
Reviews authorization in an API or codebase: every endpoint has an authentication check, object-level ownership (IDOR), server-side role checks, tenant isolation and admin paths. Produces a table of endpoint, rule, evidence (file:line) and status, backed by a reproducer for every failure. A checker validates the table as markdown or CSV. Defensive review only: it reads code and names the failing check, and does not attack live systems. Use when someone says "authz review", "check authorization", "IDOR check", "who can call this endpoint", "tenant isolation review", or asks whether a service enforces access rules.

## How it works
1. **Scope gate.** Write the repository, framework, commit, endpoint definition, and the enumeration command. Stop and ask if the repository is not available or the framework is unknown.
2. **Enumerate routes.** Run the search for the framework in `references/endpoint-enumeration.md`. Record the count, and check it against the router file. A mismatch means a route is missing from the list.
3. **Map the auth layer.** Find the middleware, decorators or dependency that verifies identity, and whether the default is deny or allow. Cite it with file:line.
4. **Build the table.** For each endpoint, write an `authn` row. Add `owner` when the path has an id, `role` when the action is restricted, `tenant` when data is per tenant, and `admin` for admin paths.
5. **Decide each row.** Open the cited code. Write PASS if the check runs on the server before data is read or changed, FAIL if it does not, UNVERIFIED if the path cannot be reached.
6. **Reproduce each FAIL.** Write the request, for example `curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $USER_B" https://staging.example/orders/123`, the observed status, and the expected status.
7. **Check and fix the review.** Save `authz-review.md`, run `python -I scripts/check_authz_table.py authz-review.md --repo <repo path>`, correct every FAIL in the checker (bad evidence, missing rows, wrong status), and rerun until there are no FAILs and the score is at least 90.
8. **Return the table, the findings and the status line.**

## Install
```sh
git clone https://github.com/mrigankad/authz-review ~/.claude/skills/authz-review
```
Restart Claude Code, then ask for it by name or run `/authz-review`.

## Check the output
Every run ends with a checker pass. You can also run it yourself, no dependencies:
```sh
python scripts/check_authz_table.py scripts/examples/authz-review.sample.md
```

## The rules (14)
| # | Rule |
|---|---|
| 1 | Enumerate from the router, not the docs |
| 2 | Every endpoint has an authentication row |
| 3 | Check ownership at query time |
| 4 | Role checks run on the server, from the verified identity |
| 5 | Tenant comes from the identity, never from the request |
| 6 | Every list and export filters the same way as the single item |
| 7 | Admin paths get their own router and their own check |
| 8 | Deny by default in the router |
| 9 | Background jobs and webhooks are endpoints too |
| 10 | Choose one response for another user's object and keep it |
| 11 | Mark PASS only with a line you read |
| 12 | Mark UNVERIFIED when a path is not reached |
| 13 | Reproduce every FAIL with a request |
| 14 | Keep the review separate from the fix |

Full rules with examples are in [SKILL.md](SKILL.md).

## Repo layout
| Path | What |
|---|---|
| `SKILL.md` | the skill Claude loads |
| `references/admin-and-role-checklist.md` | admin and role checklist |
| `references/endpoint-enumeration.md` | endpoint enumeration |
| `references/idor-and-tenant-patterns.md` | idor and tenant patterns |
| `scripts/check_authz_table.py` | output checker |

## Part of a set
One of a family of Claude Code skills that ship with a checker and a designed README. See also [humanize](https://github.com/mrigankad/humanize).

## Contributing
See [CONTRIBUTING.md](CONTRIBUTING.md).

## License
[MIT](LICENSE)
