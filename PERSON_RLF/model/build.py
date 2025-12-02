"""Build backbone model for TBPS.
Image size: 384x128"""
import os
import torch
import logging
from pathlib import Path
import warnings
from safetensors.torch import load_file

from ..utils.layer_resize import (
    resize_pos_embed,
    resize_text_pos_embedding,
    resize_token_embedding,
)
from ..utils.parse_module_str import parse_module_str

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


def build_backbone_with_proper_layer_resize(backbone_cfg, checkpoint_path: str = None, state_dict=None):
    """
    Build backbone model with proper layer resizing for TBPS.

    Args:
        backbone_cfg (dict-like): Configuration for the backbone model.
        checkpoint_path (str|None): optional path to a checkpoint. If None/empty or not found,
                                    we will build the model without loading external weights.
        state_dict (dict|None): optional preloaded weights (takes precedence if given).
    Returns:
        model (nn.Module): Backbone model (with weights loaded if available).
    """
    # Make a modifiable copy if it's a dict-like object
    try:
        modifiable_backbone_cfg = dict(backbone_cfg)
    except Exception:
        # OmegaConf DictConfig, etc.
        from omegaconf import OmegaConf
        modifiable_backbone_cfg = OmegaConf.to_container(backbone_cfg, resolve=True)

    backbone_type = modifiable_backbone_cfg.pop("type")
    logger.info(f"Building backbone model: {backbone_type}")

    # ---- Determine checkpoint path safely (optional) ----
    # If function arg provided -> use it, else try cfg["path"]
    if not checkpoint_path:
        checkpoint_path = modifiable_backbone_cfg.pop("path", None)
    # Normalize to string
    if checkpoint_path is not None:
        checkpoint_path = str(checkpoint_path).strip()
        if checkpoint_path == "":
            checkpoint_path = None

    # Extract a few fields used later (with safety)
    original_model_include_cls_token = modifiable_backbone_cfg.get(
        "original_model_include_cls_token", True
    )

    # vision_config might be a nested object; guard carefully
    vc = modifiable_backbone_cfg.get("vision_config", {})
    image_size = getattr(vc, "image_size", None) or vc.get("image_size", (224, 224))
    patch_size = getattr(vc, "patch_size", None) or vc.get("patch_size", 16)

    # Defensive defaults
    if isinstance(image_size, (list, tuple)) and len(image_size) == 2:
        image_height, image_width = int(image_size[0]), int(image_size[1])
    else:
        image_height, image_width = 224, 224
    try:
        patch_size = int(patch_size)
    except Exception:
        patch_size = 16

    config_type = modifiable_backbone_cfg.pop("config_type")

    # Parse configuration into Config object
    config = parse_module_str(config_type)(**modifiable_backbone_cfg)

    # ---- Try to load an external state dict (optional) ----
    original_state_dict = None

    # state_dict param has highest priority (already loaded by caller)
    if state_dict is not None:
        original_state_dict = state_dict
        logger.info("Using provided state_dict argument for backbone weights.")

    # If not provided, try to load from checkpoint_path (if exists)
    elif checkpoint_path is not None:
        p = Path(checkpoint_path)
        if p.exists():
            ext = p.suffix.lower()
            logger.info(f"Loading backbone checkpoint from: {p}")
            if ext == ".bin":
                import torch
                original_state_dict = torch.load(str(p), map_location="cpu")
            elif ext == ".safetensors":
                from safetensors.torch import load_file
                original_state_dict = load_file(str(p))
            else:
                logger.warning(f"Unknown checkpoint extension {ext}, skip loading.")
        else:
            logger.warning(f"Backbone checkpoint not found at {p}. Continue without external weights.")

    # ---- Build the model skeleton ----
    model = parse_module_str(backbone_type)(config=config)

    # If we have no external weights -> return model as-is
    if original_state_dict is None:
        logger.warning("No external checkpoint/state_dict provided. Returning randomly-initialized backbone.")
        return model

    # ---- If we *do* have a state dict, handle resizing & load ----

    # Try to infer names for embeddings (guard all access)
    text_model_position_embedding = None
    text_model_position_embedding_shape = None
    text_model_token_embedding = None
    text_model_token_embedding_shape = None
    image_model_position_embedding = None
    image_model_position_embedding_shape = None

    for name, param in model.named_parameters():
        if "visual" not in name and "vision" not in name:
            if "position" in name and "embed" in name:
                text_model_position_embedding = name
                text_model_position_embedding_shape = param.shape[0]
            if "token" in name and "embed" in name:
                text_model_token_embedding = name
                text_model_token_embedding_shape = param.shape[0]
        if "position" in name and "embed" in name and (
            "vision" in name or "visual" in name or "image" in name
        ):
            image_model_position_embedding = name
            image_model_position_embedding_shape = param.shape[0]

    logger.info(f"Name of position embeddings for text model: {text_model_position_embedding}")
    logger.info(f"Name of token embeddings for text model: {text_model_token_embedding}")
    logger.info(f"Name of position embeddings for image model: {image_model_position_embedding}")

    # Helper to check key existence in the original state dict safely
    def _has_key(sd, k):
        return (sd is not None) and (k is not None) and (k in sd)

    # Resize position embeddings for text model
    if _has_key(original_state_dict, text_model_position_embedding) and \
       text_model_position_embedding_shape is not None and \
       original_state_dict[text_model_position_embedding].shape[0] != text_model_position_embedding_shape:
        logger.info(
            f"Resized {text_model_position_embedding} from "
            f"{original_state_dict[text_model_position_embedding].shape[0]} "
            f"to {text_model_position_embedding_shape}"
        )
        original_state_dict[text_model_position_embedding] = resize_text_pos_embedding(
            original_state_dict[text_model_position_embedding],
            target_dim=text_model_position_embedding_shape,
        )

    # Resize token embeddings for text model
    if _has_key(original_state_dict, text_model_token_embedding) and \
       text_model_token_embedding_shape is not None and \
       original_state_dict[text_model_token_embedding].shape[0] != text_model_token_embedding_shape:
        logger.info(
            f"Resized {text_model_token_embedding} for text model from "
            f"{original_state_dict[text_model_token_embedding].shape[0]} "
            f"to {text_model_token_embedding_shape}"
        )
        original_state_dict[text_model_token_embedding] = resize_token_embedding(
            original_state_dict[text_model_token_embedding],
            new_num_tokens=text_model_token_embedding_shape,
        )

    # Resize position embeddings for image model
    if _has_key(original_state_dict, image_model_position_embedding) and \
       image_model_position_embedding_shape is not None and \
       original_state_dict[image_model_position_embedding].shape[0] != image_model_position_embedding_shape:
        logger.info(
            f"Resized {image_model_position_embedding} for image model from "
            f"{original_state_dict[image_model_position_embedding].shape[0]} "
            f"to {image_model_position_embedding_shape}"
        )
        num_visual_vertical_patches = int(image_height / patch_size)
        num_visual_horizontal_patches = int(image_width / patch_size)
        original_state_dict[image_model_position_embedding] = resize_pos_embed(
            original_state_dict[image_model_position_embedding],
            height=num_visual_vertical_patches,
            width=num_visual_horizontal_patches,
            original_model_include_cls_token=original_model_include_cls_token,
        )

    # Keep only keys that exist in current model
    necessary_keys = set(model.state_dict().keys())
    for key in list(original_state_dict.keys()):
        if key not in necessary_keys:
            del original_state_dict[key]

    # Finally load
    missing, unexpected = model.load_state_dict(original_state_dict, strict=False)
    if len(missing) or len(unexpected):
        logger.warning(f"Backbone load_state_dict: missing={len(missing)}, unexpected={len(unexpected)}")

    return model
