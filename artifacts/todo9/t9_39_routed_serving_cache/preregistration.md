# T9_39 pre-registration — routed 13-core serving + verified cache

- Host: SmolLM2-135M-Instruct, bus layer 28, fresh rank-8 socket.
- Cores: all 13, including calendar_arith selector S.
- Calibration: <=256 items (dev templates); held-out eval: 20/core.
- Cache: verified envelopes keyed by program/core/spec/prompt/
  derivation/expected/mode; verify-on-load; invalidation on key change.
- Gate: 0 wrong certified, 0 selector false fires, cache hits byte-equivalent,
  tampered/stale/wrong-key rejected, cache-free offline verify passes.
