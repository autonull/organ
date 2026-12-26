# T9-3 — Minimal, portable, scaling frontier

Dev-only unified grid (`tools/run_frontier.py`) delegating to `tools/run_experiment.py` on identical skill/split hashes with `b_init=fixed` (0.00 pp init spread). No tuning on confirmation, OOD, or full_test.

Grid mode: `full`, cells: 12, eval split: `heldout`.

Scaling fit: `lift ≈ b0 + b1*log10(host_params) + b2*log10(socket_params) + b3*log10(labels)`

Coefficients: `[0.732706, -0.146058, 0.050051, 0.173017]`, R² = 0.5035, n = 12.

| Host | Labels | Rank | Socket params | % host | base | organ | sham | lift | wall s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SmolLM2-135M-Instruct | 2 | 1 | 1152 | 0.000856 | 0.3750 | 0.2188 | 0.1250 | -0.1562 | 22.91 |
| SmolLM2-135M-Instruct | 2 | 2 | 2304 | 0.001713 | 0.3750 | 0.2188 | 0.2188 | -0.1562 | 22.33 |
| SmolLM2-135M-Instruct | 2 | 8 | 9216 | 0.006851 | 0.3750 | 0.2188 | 0.0938 | -0.1562 | 23.05 |
| SmolLM2-135M-Instruct | 16 | 1 | 1152 | 0.000856 | 0.3750 | 0.2188 | 0.2188 | -0.1562 | 22.65 |
| SmolLM2-135M-Instruct | 16 | 2 | 2304 | 0.001713 | 0.3750 | 0.2500 | 0.2188 | -0.1250 | 22.57 |
| SmolLM2-135M-Instruct | 16 | 8 | 9216 | 0.006851 | 0.3750 | 0.2188 | 0.1562 | -0.1562 | 22.28 |
| Qwen2.5-0.5B-Instruct | 2 | 1 | 1792 | 0.000363 | 0.5938 | 0.2188 | 0.5312 | -0.3750 | 29.2 |
| Qwen2.5-0.5B-Instruct | 2 | 2 | 3584 | 0.000725 | 0.5938 | 0.2188 | 0.5938 | -0.3750 | 29.2 |
| Qwen2.5-0.5B-Instruct | 2 | 8 | 14336 | 0.002902 | 0.5938 | 0.2188 | 0.5000 | -0.3750 | 28.54 |
| Qwen2.5-0.5B-Instruct | 16 | 1 | 1792 | 0.000363 | 0.5938 | 0.5000 | 0.5625 | -0.0938 | 29.96 |
| Qwen2.5-0.5B-Instruct | 16 | 2 | 3584 | 0.000725 | 0.5938 | 0.5312 | 0.7188 | -0.1875 | 30.9 |
| Qwen2.5-0.5B-Instruct | 16 | 8 | 14336 | 0.002902 | 0.5938 | 0.6562 | 0.5312 | +0.0625 | 29.66 |

## Controller portability: SmolLM2-135M-Instruct → SmolLM2-360M: HOLD

Source accuracy `{"base": 0.0625, "null": 0.0625, "organ": 0.0625, "sham": 0.0625}`; target accuracy `{"base": 0.0, "null": 0.0, "organ": 0.0, "sham": 0.0}`; target lift `+0.0000`.

Geometric boundary: `{"cross_width_projection_error": 1.0, "d_model_source": 576, "d_model_target": 960, "source_explained_variance": 0.8408917784690857, "subspace_cosine_mean": 0.0, "subspace_cosine_min": 0.0, "target_explained_variance": 0.8174522519111633}`.

Source accuracy `{'base': 0.0625, 'null': 0.0625, 'organ': 0.0625, 'sham': 0.0625}` (source lift +0.0000); cross-width projection residual 1.0 and zero source lift at the 100-step budget both contribute to the HOLD.

zero-shot transfer HOLD: rank-matched principal subspaces differ; see geometric_boundary.subspace_cosine_min. Receipt `artifacts/todo9/t9_3_portability_same_family/run.db`.

## Controller portability: SmolLM2-135M-Instruct → Qwen2.5-0.5B-Instruct: HOLD

Source accuracy `{"base": 0.0625, "null": 0.0625, "organ": 0.0625, "sham": 0.0625}`; target accuracy `{"base": 0.5, "null": 0.5, "organ": 0.5, "sham": 0.5}`; target lift `+0.0000`.

Geometric boundary: `{"cross_width_projection_error": 1.0, "d_model_source": 576, "d_model_target": 896, "source_explained_variance": 0.8408917784690857, "subspace_cosine_mean": 0.0, "subspace_cosine_min": 0.0, "target_explained_variance": 0.8765808939933777}`.

Source accuracy `{'base': 0.0625, 'null': 0.0625, 'organ': 0.0625, 'sham': 0.0625}` (source lift +0.0000); cross-width projection residual 1.0 and zero source lift at the 100-step budget both contribute to the HOLD.

zero-shot transfer HOLD: rank-matched principal subspaces differ; see geometric_boundary.subspace_cosine_min. Receipt `artifacts/todo9/t9_3_portability_cross_family/run.db`.

## Bounded minimal recipe confirmation (2 labels, rank 2, 128 items)

`HOLD`: base 0.2188 → organ 0.3125 (sham 0.2188, null 0.2188, lift +9.38 pp), below the 0.10 effect floor; no full-test tuning. Receipt `artifacts/todo9/t9_3_minimal_confirmation/run.db`.
