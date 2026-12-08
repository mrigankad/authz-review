# Contributing

## Changing the table format
The checker finds the table by its column names: Endpoint, Rule, Evidence, Status. If you rename a column or add a rule, change `RULES` or the column lookup in `scripts/check_authz_table.py`, the vocabulary in `SKILL.md` (Working rules and Rules per endpoint), and the test matrix in `references/admin-and-role-checklist.md` in the same commit.

## Changing a check
1. Edit the check in `scripts/check_authz_table.py`. Each check prints one OK, WARN or FAIL line.
2. Update the matching rule in `SKILL.md` and the example in `references/`.
3. Run the good sample and the bad CSV. The good sample must still score 90 or more, and the bad CSV must still score 40 or lower.

## Testing
```sh
python -I scripts/check_authz_table.py scripts/examples/authz-review.sample.md
python -I scripts/check_authz_table.py scripts/examples/authz-table.bad.csv
python -I scripts/check_authz_table.py scripts/examples/authz-review.sample.md --repo <path to a checkout>
```
The `--repo` run is expected to report missing evidence files for the sample, because the sample cites a repository that is not in this folder.

## Style
Plain words. No em or en dashes in skill text, examples or checker messages. Examples are invented and name no company or person. Review only code the user owns or is asked to review. Do not add steps that exploit a live system.
