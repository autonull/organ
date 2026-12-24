"""Tests for learned base-error abstention probes."""

from __future__ import annotations

import torch

from organforge.experiments.abstention import (
    LinearErrorProbe,
    train_linear_error_probe,
)


def test_linear_error_probe_learns_separable_features_and_roundtrips():
    torch.manual_seed(0)
    negatives = torch.randn(20, 4) - 2.0
    positives = torch.randn(20, 4) + 2.0
    features = torch.cat([negatives, positives], dim=0)
    labels = [0] * 20 + [1] * 20
    probe = train_linear_error_probe(
        features, labels, l2=0.1, steps=200, lr=0.2, seed=0
    )
    pred_neg = probe.score(negatives)
    pred_pos = probe.score(positives)
    assert float(pred_pos.mean()) > float(pred_neg.mean())
    restored = LinearErrorProbe.from_dict(probe.to_dict())
    assert torch.allclose(probe.score(features), restored.score(features))
    assert probe.to_dict()["l2"] == 0.1
