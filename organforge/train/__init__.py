"""Training subsystem (README §7).

Socket training on frozen hosts, curriculum, self-label safety and the
training-worker pipeline. M4-4: socket training with grad isolation.
M4-5: self-label safety. P3-2: integrated self-labeling pipeline.
P3-3: task-loss socket training on frozen host.
"""

from organforge.train.genesis import (  # noqa: F401
    GENESIS_BANNER,
    GenesisConfig,
    GenesisResult,
    genesis_available,
    genesis_banner,
    genesis_train,
)
from organforge.train.pipeline import (
    PipelineResult,
    SelfLabelPipeline,
    run_self_label_pipeline,
)
from organforge.train.self_label import (
    Label,
    LabelDecision,
    SelfLabeler,
    SelfLabelResult,
)
from organforge.train.socket_train import (
    TrainResult,
    TorchSocket,
    host_fingerprint,
    train_socket,
    zero_init_socket_is_noop,
)
from organforge.train.task_train import (
    TaskTrainConfig,
    TaskTrainResult,
    TaskTrainer,
    train_socket_on_task,
)

__all__ = [
    "GENESIS_BANNER",
    "GenesisConfig",
    "GenesisResult",
    "Label",
    "LabelDecision",
    "PipelineResult",
    "SelfLabelPipeline",
    "SelfLabeler",
    "SelfLabelResult",
    "TaskTrainConfig",
    "TaskTrainResult",
    "TaskTrainer",
    "TorchSocket",
    "TrainResult",
    "genesis_available",
    "genesis_banner",
    "genesis_train",
    "host_fingerprint",
    "run_self_label_pipeline",
    "train_socket",
    "train_socket_on_task",
    "zero_init_socket_is_noop",
]
