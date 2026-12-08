#!/usr/bin/env python3
"""Validate an authorization review table (markdown report or CSV).

Usage:
    python check_authz_table.py authz-review.md
    python check_authz_table.py authz-table.csv --repo /path/to/repo

The table needs the columns Endpoint, Rule, Evidence and Status. Rule is one of
authn, owner, role, tenant, admin. Status is PASS, FAIL or UNVERIFIED. PASS and
FAIL rows cite evidence as path/to/file.ext:line.

Checks: table present, rule and status vocabulary, evidence format, duplicate
rows, every endpoint has an authn row, path parameters have an owner row,
admin paths have an admin row, tenant paths have a tenant row, role evidence
is not in client code, FAIL rows have a findings entry with observed output,
and (markdown only) the scope gate, test run and final status line.
With --repo, each cited file must exist and each cited line must be inside
the file.

Each check prints one OK, WARN or FAIL line. Score: OK counts 1, WARN counts
0.5, FAIL counts 0, over all checks. If a row-level check fails (vocabulary,
evidence, coverage), the score is capped at 40. Exit code is always 0.
"""
import argparse
import csv
import io
import os
import re

RULES = ("authn", "owner", "role", "tenant", "admin")
STATUSES = ("PASS", "FAIL", "UNVERIFIED")
EVIDENCE_RE = re.compile(r"^`?([\w./\\-]+\.\w+):(\d+)`?$")
PATH_PARAM_RE = re.compile(r"\{[^}]+\}|:[A-Za-z_]\w*|<[^>]+>")
ADMIN_RE = re.compile(r"/admin(/|$)", re.I)
CLIENT_PATH_RE = re.compile(r"(^|/)(components|pages|ui|frontend|client|web)/", re.I)
STATUS_RE = re.compile(r"^Status:\s*(DONE_WITH_CONCERNS|DONE|BLOCKED)\s*$")
ROW_CAP = 40


def norm_header(cells):
    return [c.strip().lower() for c in cells]


def rows_from_csv(text):
    reader = csv.reader(io.StringIO(text))
    data = [r for r in reader if r and any(c.strip() for c in r) and not r[0].lstrip().startswith("#")]
    if not data:
        return None, []
    header = norm_header(data[0])
    if not {"endpoint", "rule", "evidence", "status"} <= set(header):
        return None, []
    rows = []
    for cells in data[1:]:
        cells = cells + [""] * (len(header) - len(cells))
        rows.append(dict(zip(header, [c.strip() for c in cells])))
    return header, rows


def rows_from_markdown(lines):
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|$", lines[i + 1].strip()):
            header = norm_header(line.strip("|").split("|"))
            if {"endpoint", "rule", "evidence", "status"} <= set(header):
                rows, j = [], i + 2
                while j < len(lines) and lines[j].strip().startswith("|"):
                    cells = [c.strip() for c in lines[j].strip().strip("|").split("|")]
                    cells += [""] * (len(header) - len(cells))
                    rows.append(dict(zip(header, cells)))
                    j += 1
                return header, rows
            i += 1
        else:
            i += 1
    return None, []


def sections(lines):
    out, current = {}, None
    for line in lines:
        m = re.match(r"^##\s+(.*\S)\s*$", line)
        if m:
            current = m.group(1).lower()
            out.setdefault(current, [])
        elif re.match(r"^#\s", line):
            current = None
        elif current is not None:
            out[current].append(line)
    return out


def find(secs, key):
    for title, body in secs.items():
        if key in title:
            return body
    return None


def add(results, status, msg):
    results.append((status, msg))


def endpoint_path(endpoint):
    parts = endpoint.split()
    return parts[-1] if parts else endpoint


def check_rows(rows, results):
    """Return (row-level fail flag)."""
    fail_flag = False
    if not rows:
        add(results, "FAIL", "authorization table has no rows")
        return True
    endpoints = sorted({r.get("endpoint", "") for r in rows if r.get("endpoint", "")})
    add(results, "OK", f"table has {len(rows)} rows for {len(endpoints)} endpoints")

    bad_rule = [f"{r.get('endpoint') or '?'}:{r.get('rule')}" for r in rows if r.get("rule") not in RULES]
    bad_status = [f"{r.get('endpoint') or '?'}:{r.get('status')}" for r in rows if r.get("status") not in STATUSES]
    if bad_rule:
        add(results, "FAIL", f"rule must be one of {', '.join(RULES)}: {', '.join(bad_rule[:6])}")
        fail_flag = True
    else:
        add(results, "OK", "every rule is in the fixed vocabulary")
    if bad_status:
        add(results, "FAIL", f"status must be PASS, FAIL or UNVERIFIED: {', '.join(bad_status[:6])}")
        fail_flag = True
    else:
        add(results, "OK", "every status is PASS, FAIL or UNVERIFIED")

    no_endpoint = [i + 1 for i, r in enumerate(rows) if not r.get("endpoint")]
    if no_endpoint:
        add(results, "FAIL", f"rows without an endpoint: {no_endpoint[:6]}")
        fail_flag = True

    bad_ev = [r.get("endpoint", "?") + " " + r.get("rule", "?") for r in rows
              if r.get("status") in ("PASS", "FAIL") and not EVIDENCE_RE.match(r.get("evidence", ""))]
    if bad_ev:
        add(results, "FAIL", f"PASS or FAIL rows need evidence as file:line: {'; '.join(bad_ev[:5])}")
        fail_flag = True
    else:
        add(results, "OK", "every PASS or FAIL row cites file:line evidence")

    keys = [(r.get("endpoint", ""), r.get("rule", "")) for r in rows]
    dups = sorted({k for k in keys if keys.count(k) > 1 and k[0]})
    if dups:
        add(results, "FAIL", f"duplicate endpoint and rule rows: {dups[:4]}")
        fail_flag = True
    else:
        add(results, "OK", "no duplicate endpoint and rule rows")

    have = {(r.get("endpoint", ""), r.get("rule", "")) for r in rows}
    coverage_issues = []
    for ep in endpoints:
        path = endpoint_path(ep)
        if (ep, "authn") not in have:
            coverage_issues.append(f"{ep} lacks authn")
        if PATH_PARAM_RE.search(path) and (ep, "owner") not in have:
            coverage_issues.append(f"{ep} has a path id but no owner row")
        if ADMIN_RE.search(path) and (ep, "admin") not in have:
            coverage_issues.append(f"{ep} is an admin path with no admin row")
        if "tenant" in path.lower() and (ep, "tenant") not in have:
            coverage_issues.append(f"{ep} is tenant scoped with no tenant row")
    if coverage_issues:
        add(results, "FAIL", f"{len(coverage_issues)} coverage gap(s): " + "; ".join(coverage_issues[:5]))
        fail_flag = True
    else:
        add(results, "OK", "every endpoint has its required rules (authn, owner, admin, tenant)")

    client_role = [r.get("evidence", "") for r in rows if r.get("rule") == "role" and CLIENT_PATH_RE.search(r.get("evidence", ""))]
    if client_role:
        add(results, "WARN", f"{len(client_role)} role row(s) cite client code; the server must enforce the role too")
    else:
        add(results, "OK", "role evidence is not in client code")

    unverified = [r.get("endpoint", "?") for r in rows if r.get("status") == "UNVERIFIED"]
    if unverified:
        add(results, "WARN", f"{len(unverified)} UNVERIFIED row(s) remain: {', '.join(unverified[:4])}")
    return fail_flag


def check_repo(rows, repo, results):
    if not repo:
        add(results, "OK", "evidence format is file:line (pass --repo to open each cited line)")
        return False
    missing, beyond = [], []
    cache = {}
    for r in rows:
        m = EVIDENCE_RE.match(r.get("evidence", ""))
        if not m or r.get("status") not in ("PASS", "FAIL"):
            continue
        rel, line = m.group(1), int(m.group(2))
        full = os.path.join(repo, rel.replace("\\", os.sep))
        if not os.path.isfile(full):
            missing.append(rel)
            continue
        if full not in cache:
            with open(full, encoding="utf-8", errors="replace") as fh:
                cache[full] = sum(1 for _ in fh)
        if line < 1 or line > cache[full]:
            beyond.append(f"{rel}:{line}")
    if missing:
        add(results, "FAIL", f"evidence files not found under repo: {', '.join(sorted(set(missing))[:5])}")
    if beyond:
        add(results, "FAIL", f"evidence lines past end of file: {', '.join(beyond[:5])}")
    if not missing and not beyond:
        add(results, "OK", "every cited evidence line exists in the repository")
    return bool(missing or beyond)


def check_markdown(lines, rows, results):
    secs = sections(lines)
    scope = find(secs, "scope")
    if scope is None:
        add(results, "FAIL", "scope gate section missing")
    else:
        text = "\n".join(scope)
        if re.search(r"rg |grep|find |search|enumerat", text, re.I):
            add(results, "OK", "scope gate names the enumeration command")
        else:
            add(results, "WARN", "scope gate names no enumeration command")
    if find(secs, "auth layer") is None:
        add(results, "WARN", "auth layer section missing")
    else:
        add(results, "OK", "auth layer section present")
    findings = find(secs, "finding")
    fails = [r for r in rows if r.get("status") == "FAIL"]
    if fails:
        body = "\n".join(findings or [])
        if findings is None:
            add(results, "FAIL", f"{len(fails)} FAIL row(s) but no Findings section")
        elif "observed" in body.lower() and re.search(r"`[^`]+`", body):
            add(results, "OK", "findings give a reproducer command and observed output")
        else:
            add(results, "FAIL", "findings lack a reproducer command with observed output")
    else:
        add(results, "OK", "no FAIL rows, so no findings are required")
    if find(secs, "test run") is None:
        add(results, "WARN", "test run section missing; record what the suite covers")
    else:
        add(results, "OK", "test run section present")

    stripped = [ln.replace("*", "").replace("`", "").strip() for ln in lines]
    hits = [(i, STATUS_RE.match(s).group(1)) for i, s in enumerate(stripped) if STATUS_RE.match(s)]
    if not hits:
        add(results, "FAIL", "final status line missing (Status: DONE, DONE_WITH_CONCERNS or BLOCKED)")
        return
    status = hits[-1][1]
    unverified = [r for r in rows if r.get("status") == "UNVERIFIED"]
    if status == "DONE" and fails:
        add(results, "FAIL", f"status is DONE but {len(fails)} FAIL row(s) remain")
    elif status == "DONE" and unverified:
        add(results, "WARN", "status is DONE but UNVERIFIED rows remain; use DONE_WITH_CONCERNS")
    elif status == "DONE_WITH_CONCERNS" and not (fails or unverified):
        add(results, "WARN", "status is DONE_WITH_CONCERNS but no row is FAIL or UNVERIFIED; use DONE")
    elif status == "BLOCKED" and not any(s.lower().startswith("reason:") for s in stripped):
        add(results, "WARN", "status is BLOCKED with no Reason line")
    else:
        add(results, "OK", f"status is {status} and matches the table")


def lint(text, is_csv, repo, results):
    """Fill results. Returns True when a row-level check failed."""
    if is_csv:
        _, rows = rows_from_csv(text)
        lines = []
    else:
        lines = text.splitlines()
        _, rows = rows_from_markdown(lines)
    if not rows:
        add(results, "FAIL", "authorization table not found: needs columns Endpoint, Rule, Evidence, Status")
        return True
    row_fail = check_rows(rows, results)
    repo_fail = check_repo(rows, repo, results)
    if not is_csv:
        check_markdown(lines, rows, results)
    return row_fail or repo_fail


def main():
    ap = argparse.ArgumentParser(description="Validate an authorization review table (markdown or CSV).")
    ap.add_argument("table", help="authz-review.md or a CSV with endpoint,rule,evidence,status columns")
    ap.add_argument("--repo", help="repository root; cited files and lines are opened and checked")
    args = ap.parse_args()
    results = []
    cap = 100
    try:
        with open(args.table, encoding="utf-8") as fh:
            text = fh.read()
        is_csv = args.table.lower().endswith(".csv")
        if lint(text, is_csv, args.repo, results):
            cap = ROW_CAP
    except OSError as exc:
        add(results, "FAIL", f"could not read {args.table}: {exc}")
        cap = 0
    for status, msg in results:
        print(f"{status:<5} {msg}")
    ok = sum(1 for s, _ in results if s == "OK")
    warn = sum(1 for s, _ in results if s == "WARN")
    fail = sum(1 for s, _ in results if s == "FAIL")
    total = len(results) or 1
    score = min(cap, round(100 * (ok + 0.5 * warn) / total))
    print()
    print(f"OK {ok}  WARN {warn}  FAIL {fail}  of {len(results)} checks")
    print(f"Score: {score}/100")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
