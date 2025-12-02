from pathlib import Path
import os
import torch
import fire
from safetensors.torch import save_file

# === Bổ sung tất cả kiểu có thể gặp trong Lightning checkpoint ===
import omegaconf.listconfig
import omegaconf.base
import typing
import collections

torch.serialization.add_safe_globals([
    omegaconf.listconfig.ListConfig,
    omegaconf.base.ContainerMetadata,
    typing.Any,
    list,
    dict,
    tuple,
    set,
    collections.defaultdict,
])

def extract_backbone_from_ckpt(
    ckpt_path: str | Path,
    target_format: str = "safetensors",
    output_dir: str | Path = ".",
) -> str | Path:
    """
    Extract the backbone from the checkpoint file.

    Args:
        ckpt_path (str | Path): Path to checkpoint (.ckpt file)
        target_format (str): 'safetensors' or 'pt'
        output_dir (str | Path): Folder to save extracted backbone
    """
    ckpt_path = Path(ckpt_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"🔹 Loading checkpoint: {ckpt_path}")
    # ⚠️ weights_only=False để đọc cả cấu trúc Lightning cũ
    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)

    if "state_dict" not in ckpt:
        raise KeyError("❌ Checkpoint không chứa key 'state_dict'!")

    state_dict = ckpt["state_dict"]
    backbone = {k.replace("model.backbone.", ""): v for k, v in state_dict.items() if "model.backbone." in k}

    if not backbone:
        print("⚠️ Không tìm thấy key nào chứa 'model.backbone.' trong state_dict")
    else:
        print(f"✅ Found {len(backbone)} backbone parameters")

    target_path = output_dir / f"backbone.{target_format}"

    if target_format == "safetensors":
        save_file(backbone, str(target_path))
    else:
        torch.save(backbone, target_path)

    print(f"✅ Saved backbone to: {target_path}")
    return target_path


if __name__ == "__main__":
    fire.Fire(extract_backbone_from_ckpt)
