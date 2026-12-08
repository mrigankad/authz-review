# IDOR and tenant patterns

An insecure direct object reference (IDOR) happens when an id from the request selects an object and the server does not check that the caller may see or change it. Tenant isolation failures are the same flaw with a tenant id instead of an owner id.

The reviewer's job is to find where the id enters, then find the first line where the object is loaded, and confirm that the owner or tenant is part of that load or is checked right after it.

## Pattern 1: owner filter in the query (PASS)

```python
order = Order.objects.get(id=order_id, account_id=request.user.account_id)
```

Evidence: the filter is in the same statement as the load. A foreign id returns no row, so the handler returns 404.

## Pattern 2: load, then compare (PASS, with care)

```python
order = Order.objects.get(id=order_id)
if order.account_id != request.user.account_id:
    raise NotFound()
```

Evidence: the comparison runs before any field is read or returned. Check that no branch returns data before the comparison, such as a serializer call that logs the object.

## Pattern 3: load by id only (FAIL)

```python
order = Order.objects.get(id=order_id)
return Response(OrderSerializer(order).data)
```

Reproduce: log in as account B, call the route with an order id from account A. Observed 200 with account A's data. Expected 404.

## Pattern 4: filter from the request (FAIL)

```python
tenant_id = request.GET.get("tenant_id")
rows = Report.objects.filter(tenant_id=tenant_id)
```

The tenant comes from the caller. Reproduce: a token for tenant A with `tenant_id=B` returns B's rows. The fix reads the tenant from the verified identity and never from the query.

## Pattern 5: the export that forgot the filter (FAIL)

The single-item route filters by owner. The export route runs `Order.objects.all()` with a date range and writes a CSV. Review the export as a separate row, because it is a different endpoint with a different query. The table row for `GET /orders/export` is FAIL with the line of the unfiltered query.

## Pattern 6: row-level policy in the database (PASS)

The application sets the tenant on the connection, and the database policy restricts every query to that tenant. Evidence is the policy definition and the line that sets the tenant on the connection. The review also confirms that the application role cannot bypass the policy: the table owner and the app role are different.

Caveat: a policy that exists but is not enabled on the table, or a role with `BYPASSRLS`, passes review only after the reviewer reads the migration that enables it.

## Pattern 7: ids that are not secret (context)

Sequential ids make enumeration easy, but enumeration is not the flaw. The flaw is the missing check. Do not mark a route FAIL only because its ids are sequential, and do not mark it PASS because the ids are random.

## What the reviewer looks for

- The first line where an id from the request is used to load an object.
- Whether the owner or tenant is in that load, or compared before the first read.
- Whether the same object is reachable through another route (list, export, search, webhook, bulk update).
- Whether a background job reruns the load with the id it was queued with, after the caller's rights may have changed.
- Whether an error message confirms that a foreign object exists.

## Writing the row

`| GET /orders/{id} | owner | orders/views.py:61 | FAIL |`. The evidence is the load line, not the decorator. The finding gives the request, the observed status and the expected status.
