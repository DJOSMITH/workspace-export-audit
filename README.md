# Workspace Export Audit

A dependency-free Python CLI for checking whether two workspace exports contain equivalent CSV data and unchanged attachments. Useful before deleting an old workspace following a migration or backup. Runs locally; no cloud account, network requests or API key required.

## Run (Python 3.10+)

```sh
python workspace_export_audit.py original.zip migrated.zip --output report.json
python -m unittest discover -s tests -v
```

Directories and ZIP files are accepted. Both exports must use matching relative paths. CSV files use UTF-8 (optional BOM), comma separators and unique nonempty headers. Row and column ordering do not affect equivalence; duplicate rows count separately. Non-CSV files are compared by SHA-256. Reports include missing and added files, missing and added columns, and counts of differing rows on common columns, without printing cell values. Exit codes: 0 equivalent nonempty exports, 1 differences or unverified data, 2 input/output error. Output files are never overwritten.

## Boundaries

This tool checks exported files, not the original live workspace. It does not prove that an export is complete, restore formulas, compare automation behavior, match renamed files, interpret spreadsheets, or verify application permissions. A passing audit is not a reason by itself to delete the source. ZIP contents are never extracted. Input limits: 32 MiB per file, 128 MiB total, 10,000 files. Reports may expose filenames and column names. Treat them as sensitive when appropriate.

## Status

Initial release candidate, 0.1.0. Unit tests use synthetic fixtures. Real-world migration validation, user adoption and external security review have not yet been established. Contributions and reproducible test cases are welcome; do not share confidential exports.

## License

MIT; see LICENSE.
