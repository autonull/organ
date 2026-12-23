# TODO5 — cross-model boundary screen for the semantic skill

Goal: test whether the verified semantic-label organ skill transfers beyond
SmolLM2-135M-Instruct.

| Model | Family | Base gap | Result | Boundary |
|---|---|---|---|---|
| SmolLM2-135M-Instruct | SmolLM | yes (21.9% OOD) | organ 62.5–75.0%, p<0.01, PASS | confirmed |
| Qwen2.5-0.5B-Instruct | Qwen | no (78.1% on held-out dev; already follows instruction) | organ scale 1000 hurt (50.0%, p=0.09) | ceiling / no gap; socket not trained to preserve existing capability |
| distilgpt2 | GPT2 | yes (0%) | organ 50% = all `A` (chance, no semantic discrimination) | base host lacks usable latent semantic representation at this layer |
| gpt2 | GPT2 | yes (0%) | base only emits newlines; not run to organ | no latent instruction/semantic signal |
| SmolLM2-135M (base) | SmolLM | yes (0%) | base only emits prompts; not run to organ | needs instruction-tuned latent representation |

Additional Qwen task screen (first-letter vowel, length parity, contains e,
last letter vowel): base biases strongly toward `A` (12.5–56.3% depending on
label balance), showing clear room, but no organ trial was run there yet.

## Interpretation
The positive result is not universal: it requires (a) a host/checkpoint with
useful latent semantics for the target rule, and (b) room below ceiling. The
canonical runner should eventually include a "preserve-capability" control when
training a new organ on an already-competent host; otherwise a new socket can
degrade base behavior.

Artifacts: `artifacts/todo5_distilgpt2_semlabel*`, `artifacts/todo5_qwen*`,
`artifacts/todo5_model_screen*.log`, `artifacts/todo5_qwen_task_screen.log`.
