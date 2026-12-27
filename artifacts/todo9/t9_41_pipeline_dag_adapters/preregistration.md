# T9_41 pre-registration — pipeline DAG + product adapters

- DAG v3: fan-out/merge, bounded retry (<=3), replayable predicates
  (comparison/range/regex/field transforms); v1/v2 receipts unchanged.
- Adapters: Python SDK, HTTP handler, CLI, OpenAI/MCP-style tools,
  all generated from the manifest/cards; same statuses/receipts.
- Gate: 0 wrong certified, every decision replayable, tampered DAG/
  receipt rejected, adapter parity, deterministic malformed errors.
