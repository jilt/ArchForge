"""PULSE, the network of the LocalSR x4 models.

The layout follows Philip Hofmann's PULSE specification (MIT, https://huggingface.co/Phips/PULSE). This file is an
independent reimplementation from HerRei/localsr-models (MIT): a 3x3 stem, residual blocks of two bias-free 3x3
convolutions, a 3x3 head with pixel shuffle, added to a fixed Magic Kernel Sharp upscale of the input.
"""
import math

import torch
from torch import nn
from torch.nn import functional as F
from safetensors.torch import load_file

OVERLAP = 32  # receptive field: 20 px LR for Quick (8 blocks), 28 px for Best (12 blocks)


def mks(x):
    x = x.abs()
    return torch.where(x <= .5, 17 / 16 - 7 / 4 * x.square(),
                       torch.where(x <= 1.5, .25 * (4 * x.square() - 11 * x + 7),
                                   torch.where(x <= 2.5, -.125 * (x - 2.5).square(), 0.)))


class MagicKernelSharp(nn.Module):
    def __init__(self, scale):
        super().__init__()
        self.scale = scale
        offsets = torch.arange(-2, 3, dtype=torch.float32)
        weights = torch.empty(3 * scale * scale, 1, 5, 5)
        for c in range(3):
            for py in range(scale):
                for px in range(scale):
                    y = mks((py + .5) / scale - .5 - offsets)
                    x = mks((px + .5) / scale - .5 - offsets)
                    weights[c * scale * scale + py * scale + px, 0] = torch.outer(y, x)
        self.register_buffer("weight", weights, persistent=False)

    def forward(self, x):
        if self.scale == 1:
            return x
        return F.pixel_shuffle(F.conv2d(F.pad(x, (2, 2, 2, 2), mode="replicate"),
                                       self.weight, groups=3), self.scale)


class PulseBlock(nn.Module):
    def __init__(self, dim):
        super().__init__()
        self.conv1 = nn.Conv2d(dim, dim, 3, padding=1, bias=False)
        self.conv2 = nn.Conv2d(dim, dim, 3, padding=1, bias=False)

    def forward(self, x):
        return x + self.conv2(F.relu(self.conv1(x)))


class PULSE(nn.Module):
    def __init__(self, dim=48, scale=4, n_blocks=8):
        super().__init__()
        if scale not in (1, 2, 3, 4) or dim < 1 or n_blocks < 1:
            raise ValueError("PULSE requires scale 1/2/3/4 and positive dim/n_blocks")
        self.scale = scale
        self.stem = nn.Conv2d(3, dim, 3, padding=1, bias=False)
        self.body = nn.Sequential(*(PulseBlock(dim) for _ in range(n_blocks)))
        self.head = nn.Sequential(nn.Conv2d(dim, 3 * scale**2, 3, padding=1),
                                  nn.PixelShuffle(scale))
        self.base = MagicKernelSharp(scale)
        self.reset_parameters()

    def reset_parameters(self):
        for module in self.modules():
            if isinstance(module, nn.Conv2d):
                nn.init.kaiming_normal_(module.weight, mode="fan_in", nonlinearity="relu")
                if module.bias is not None:
                    nn.init.zeros_(module.bias)
        with torch.no_grad():
            weight = self.head[0].weight
            base = torch.empty_like(weight[:3])
            nn.init.kaiming_uniform_(base, a=math.sqrt(5))
            for phase in range(self.scale**2):
                weight[phase::self.scale**2].copy_(base)
            weight.mul_(1e-3)

    def forward(self, x):
        feat = self.stem(x)
        feat = feat + self.body(feat)
        return self.base(x) + self.head(feat)


def load_pulse_model(path, device):
    if not str(path).lower().endswith(".safetensors"):
        raise ValueError(f"NPU upscaler (PULSE) expects a .safetensors file, got: {path}")
    state = load_file(path)
    if "stem.weight" not in state or "head.0.weight" not in state:
        raise ValueError(f"Selected file is not a PULSE/LocalSR .safetensors model: {path}")
    dim = state["stem.weight"].shape[0]
    blocks = len({k.split(".")[1] for k in state if k.startswith("body.")})
    scale = int(round((state["head.0.weight"].shape[0] // 3) ** 0.5))
    model = PULSE(dim=dim, scale=scale, n_blocks=blocks)
    model.load_state_dict(state)
    return model.eval().to(device)


@torch.inference_mode()
def upscale_pulse(model_path, image_bhwc, device, tile=256):
    """Upscale a ComfyUI IMAGE tensor [B, H, W, C] in [0, 1] using a PULSE .safetensors model."""
    model = load_pulse_model(model_path, device)
    scale = model.scale
    try:
        outputs = []
        for i in range(image_bhwc.shape[0]):
            x = image_bhwc[i, :, :, :3].permute(2, 0, 1).unsqueeze(0).to(device=device, dtype=torch.float32)
            _, _, h, w = x.shape
            if max(h, w) <= tile:
                y = model(x).clamp(0, 1)
            else:
                out = torch.empty(1, 3, scale * h, scale * w, device=device, dtype=torch.float32)
                for y0 in range(0, h, tile):
                    for x0 in range(0, w, tile):
                        y1, x1 = min(y0 + tile, h), min(x0 + tile, w)
                        ya, xa = max(0, y0 - OVERLAP), max(0, x0 - OVERLAP)
                        yb, xb = min(h, y1 + OVERLAP), min(w, x1 + OVERLAP)
                        part = model(x[:, :, ya:yb, xa:xb])
                        out[:, :, scale * y0:scale * y1, scale * x0:scale * x1] = part[
                            :, :, scale * (y0 - ya):scale * (y1 - ya), scale * (x0 - xa):scale * (x1 - xa)
                        ]
                y = out.clamp(0, 1)
            outputs.append(y[0].permute(1, 2, 0).cpu())
        return torch.stack(outputs, dim=0)
    finally:
        del model
