# Pre-registration — Frozen-host semantic label skill (remarkable target)

**Hypothesis:** a frozen SmolLM2-135M-Instruct host can acquire a new arbitrary
semantic labeling skill (animal -> A, object -> B) from a tiny trained socket
without changing base weights, and generalize to unseen words.

**Dev evidence (used only for selection; not confirmation):**
- held-out split (32 unseen words): base 15.6% -> organ 68.75% (+53.1 pp),
  17 corrected / 0 broken, exact McNemar p = 1.5e-5, all invariants and sealed
  receipt verified. Config: rank 8, 50 train steps, 64 train words, bus layer
  28, prefill_only, inference delta scale 1000, max_new 4, chat template,
  completion-only parsing.

**Frozen confirmation protocol (written before running):**
- Data: `hf_semantic_label_instruct` OOD split, 32 unseen words
  (16 animals, 16 objects), never used for development/selection.
- Model: `SmolLM2-135M-Instruct`, bus_layer=28, rank=8, lr=0.01,
  train_steps=50, all 64 train items, max_new=4, chat template on,
  prefill_only injection, inference_delta_scale=1000, target_mode=prefill,
  parse_completion_only=True.
- Seeds: 0, 1, 2 (model_init/socket_init/dataset_order/generation all = seed,
  sham_seed=seed+1).
- Conditions per seed on identical items: base, organ, sham, null.
- Decision: PASS only if all invariants/receipts verify, organ mean lift over
  max(base, sham) >= 0.25 (25 absolute points), and paired exact McNemar
  p < 0.01 on the organ-vs-base comparison per pre-registered seeds.
- No post-hoc tuning of data, prompt, scale, rank, or thresholds.
