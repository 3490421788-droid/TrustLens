"""Small adapter for the CPU window's decoded model/tokenizer bundle.

The caller supplies the bundle. This module never reads model or data paths.
"""

import io
import math

from .train import LABELS, StepOutput


class TorchRuntime:
    def __init__(
        self,
        bundle,
        *,
        learning_rate=2e-5,
        weight_decay=0.01,
        max_length=128,
        device="cpu",
    ):
        import torch

        if (
            tuple(bundle.labels) != LABELS
            or type(bundle.hidden_size) is not int
            or bundle.hidden_size <= 0
        ):
            raise ValueError("decoded model must expose the fixed five-label head")
        if device not in ("cpu", "cuda", "cuda:0"):
            raise ValueError("device must be cpu or the first CUDA device")
        if device in ("cuda", "cuda:0"):
            if not torch.cuda.is_available():
                raise ValueError("CUDA requested but unavailable; no CPU fallback")
            device = "cuda:0"
        if (
            type(learning_rate) not in (float, int)
            or not math.isfinite(learning_rate)
            or learning_rate <= 0
            or type(weight_decay) not in (float, int)
            or not math.isfinite(weight_decay)
            or weight_decay < 0
            or type(max_length) is not int
            or max_length <= 0
        ):
            raise ValueError("invalid optimizer/tokenization configuration")
        self.torch, self.bundle, self.device = torch, bundle, device
        self.model = bundle.model.to(device)
        self.model.train()
        self.optimizer = torch.optim.AdamW(
            self.model.parameters(), lr=learning_rate, weight_decay=weight_decay
        )
        self.loss_function = torch.nn.BCEWithLogitsLoss(reduction="mean")
        self.max_length, self.completed_steps = max_length, 0
        self.config = {
            "learning_rate": learning_rate,
            "weight_decay": weight_decay,
            "max_length": max_length,
            "device": device,
            "label_order": list(LABELS),
        }

    def forward(self, rows):
        torch = self.torch
        self.optimizer.zero_grad(set_to_none=True)
        tokenized = self.bundle.tokenizer(
            [row["text"] for row in rows],
            padding=True,
            truncation=True,
            max_length=self.max_length,
            return_tensors="pt",
        )
        logits = self.model(
            **{key: tensor.to(self.device) for key, tensor in tokenized.items()}
        )
        if not isinstance(logits, torch.Tensor) or tuple(logits.shape) != (
            len(rows),
            5,
        ):
            raise ValueError("decoded model must return [batch,5] logits")
        target = torch.tensor(
            [row["label_vector"] for row in rows],
            dtype=logits.dtype,
            device=logits.device,
        )
        loss = self.loss_function(logits, target)
        return StepOutput(
            tuple(
                tuple(float(x) for x in row) for row in logits.detach().cpu().tolist()
            ),
            float(loss.detach().cpu().item()),
            loss,
        )

    def backward(self, output):
        output.backward_context.backward()

    def step(self):
        self.optimizer.step()
        self.completed_steps += 1

    def checkpoint(self):
        buffer = io.BytesIO()
        value = {
            "format": "claim60.training.checkpoint.v1",
            "label_order": list(LABELS),
            "hidden_size": self.bundle.hidden_size,
            "config": self.config,
            "completed_steps": self.completed_steps,
            "model_state_dict": self.model.state_dict(),
            "optimizer_state_dict": self.optimizer.state_dict(),
            "cpu_rng_state": self.torch.get_rng_state(),
        }
        if self.device == "cuda:0":
            value["cuda_rng_state"] = self.torch.cuda.get_rng_state(0)
        self.torch.save(value, buffer)
        return buffer.getvalue()

    def _state_equal(self, left, right):
        if isinstance(left, self.torch.Tensor):
            return (
                isinstance(right, self.torch.Tensor)
                and left.dtype == right.dtype
                and self.torch.equal(left.detach().cpu(), right.detach().cpu())
            )
        if isinstance(left, dict):
            return (
                isinstance(right, dict)
                and left.keys() == right.keys()
                and all(self._state_equal(left[k], right[k]) for k in left)
            )
        if isinstance(left, (tuple, list)):
            return (
                type(left) is type(right)
                and len(left) == len(right)
                and all(
                    self._state_equal(a, b) for a, b in zip(left, right, strict=True)
                )
            )
        return left == right

    def restore(self, raw):
        value = self.torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True)
        if value["format"] != "claim60.training.checkpoint.v1" or value[
            "label_order"
        ] != list(LABELS):
            raise ValueError("checkpoint label/format mismatch")
        if (
            value["hidden_size"] != self.bundle.hidden_size
            or value["config"] != self.config
        ):
            raise ValueError("checkpoint model/config mismatch")
        if self.device == "cuda:0" and "cuda_rng_state" not in value:
            raise ValueError("CUDA checkpoint requires device RNG state")
        self.model.load_state_dict(value["model_state_dict"], strict=True)
        self.optimizer.load_state_dict(value["optimizer_state_dict"])
        self.torch.set_rng_state(value["cpu_rng_state"].cpu())
        if self.device == "cuda:0":
            self.torch.cuda.set_rng_state(value["cuda_rng_state"].cpu(), device=0)
        if not self._state_equal(
            self.model.state_dict(), value["model_state_dict"]
        ) or not self._state_equal(
            self.optimizer.state_dict(), value["optimizer_state_dict"]
        ):
            raise ValueError("checkpoint model/optimizer restored state mismatch")
        if not self.torch.equal(
            self.torch.get_rng_state(), value["cpu_rng_state"].cpu()
        ):
            raise ValueError("checkpoint CPU RNG restored state mismatch")
        if self.device == "cuda:0" and not self.torch.equal(
            self.torch.cuda.get_rng_state(0), value["cuda_rng_state"].cpu()
        ):
            raise ValueError("checkpoint CUDA RNG restored state mismatch")
        self.completed_steps = value["completed_steps"]
