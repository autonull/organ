# TODO4 F6 — Pre-registration (written before confirmation run)

**Candidate selected from F5:** `hf_arithmetic_instruct` on `SmolLM2-135M-Instruct`, canonical socket, `prefill_only` injection, inference delta scale = 100, train delta scale = 2.0, rank 8, lr 0.01, train_steps 50, all 16 train items.

**Selection basis:** F5 exploratory runs on held-out panel (seeds 0,1,2) each showed +12.50 pp (6/8 -> 7/8), fixing one first-token failure (`arith-instruct-2000-004`).

**Confirmation protocol (frozen):**
- Panel: `hf_arithmetic_instruct` OOD split (8 items, max_val=20), never used during F5 exploration.
- Seeds: 0, 1, 2; each seed seeds model_init, socket_init, dataset_order, generation (sham_seed=seed+1).
- Model: `SmolLM2-135M-Instruct`, bus_layer=28, max_new=16, chat template enabled, inference delta scale=100, prefill_only rule.
- Conditions per seed on identical items: base, organ, sham, null, through the canonical runner.
- Decision rule: PASS only if mean organ accuracy - max(mean base, mean sham) >= 0.10 across the 3 pre-registered seeds and all invariants/receipts verify. Otherwise HOLD.
- No retuning of prompt, panel, scale, or thresholds after this point.
