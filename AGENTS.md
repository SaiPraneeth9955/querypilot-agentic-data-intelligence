# QueryPilot

- Use controlled synthetic SQLite snapshots. Share one read-only boundary across web, benchmark and MCP.
- Parse and allowlist SQL before execution. Deny writes, unauthorized objects and functions at the SQLite connection as well.
- Keep provider prompts separate from untrusted data. Persist observable evidence and exclude model reasoning.
- Bound inference, retrieval, correction and result sizes. Never reinterpret a safety rejection as a repair opportunity.
- Keep frozen answer keys outside generation inputs. Compare actual results, including duplicate and NULL semantics.
- Label fixtures and synthetic data. Prove genuine inference and MCP connectivity independently.
- Verify the studio, schema explorer, evidence exports and evaluation with automated checks. Report release gaps explicitly.
- Keep credentials, private files and machine-specific paths out of Git. No publication without authorization.
