import sys
import os
from pathlib import Path
import json
import torch
import numpy as np
from typing import List, Tuple, Optional, Dict
from transformers import AutoTokenizer
from torch.nn.functional import cosine_similarity
from omegaconf import OmegaConf


# ==== ĐƯỜNG DẪN ====
# person_rlf_infer.py  -> ai_model -> app -> backend -> DATN
BASE_DIR = Path(__file__).resolve().parents[3]      # .../DATN (root repo)
PERSON_RLF_DIR = BASE_DIR / "PERSON_RLF"

# ✅ phải add ROOT (DATN) vào sys.path, KHÔNG phải PERSON_RLF
sys.path.insert(0, str(BASE_DIR))

print(f"📁 Working dir: {os.getcwd()}")
print(f"🔹 PERSON_RLF found: {PERSON_RLF_DIR.exists()} at {PERSON_RLF_DIR}")

# thử import luôn để debug
try:
    from PERSON_RLF.lightning_models import LitTBPS
    from PERSON_RLF.model.build import build_backbone_with_proper_layer_resize
    print("✅ Imported LitTBPS successfully!")
except Exception as e:
    print(f"❌ Import lightning_models failed: {e}")

# index ngoài DB
INDEX_DIR = BASE_DIR / "backend" / "app" / "ai_model" / "index"
INDEX_DIR.mkdir(parents=True, exist_ok=True)
FAISS_INDEX_PATH = INDEX_DIR / "persons.index"
IDMAP_PATH = INDEX_DIR / "persons_idmap.json"




# ============= CKPT & DEVICE =============
MODEL_CKPT = BASE_DIR / "epoch=56-val_score=49.15.ckpt"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# Dùng đúng tokenizer của mSigLIP (multilingual)
SIGLIP_TEXT_MODEL = str(PERSON_RLF_DIR / "m_siglip_checkpoints")  # <── sửa

_siglip_tokenizer = None

def _get_siglip_tokenizer():
    global _siglip_tokenizer
    if _siglip_tokenizer is None:
        _siglip_tokenizer = AutoTokenizer.from_pretrained(
            SIGLIP_TEXT_MODEL,
            use_fast=False,
        )
    return _siglip_tokenizer


# === Load mô hình VN3K (mSigLIP-based) ===
def load_model():
    print("🔹 Loading VN3K (mSigLIP-based) model...")

    try:
        from PERSON_RLF.lightning_models import LitTBPS
        from PERSON_RLF.model.build import build_backbone_with_proper_layer_resize
        print("✅ Imported LitTBPS successfully!")
    except Exception as e:
        print(f"❌ Import lightning_models failed: {e}")
    
    import torch.serialization
    import omegaconf.listconfig
    from omegaconf import OmegaConf

    torch.serialization.add_safe_globals([omegaconf.listconfig.ListConfig])
    if not OmegaConf.has_resolver("eval"):
        OmegaConf.register_new_resolver("eval", eval)

    # (MỚI) Đăng ký resolver 'tuple' để tránh lỗi nếu có chỗ resolve:
    if not OmegaConf.has_resolver("tuple"):
        OmegaConf.register_new_resolver("tuple", lambda *xs: tuple(xs))

    ckpt = torch.load(MODEL_CKPT, map_location=DEVICE, weights_only=False)
    raw_config = ckpt["hyper_parameters"]["config"]

    # ✅ QUAN TRỌNG: KHÔNG resolve interpolation ở bước clone
    # (thay resolve=True -> resolve=False)
    config = OmegaConf.create(OmegaConf.to_container(raw_config, resolve=False))

    # ===== Vô hiệu hóa mọi đường dẫn checkpoint file ngoài =====
    for k in ["checkpoint", "load_pretrained_from", "init_from_local", "pretrained_path"]:
        try:
            if hasattr(config.backbone, k):
                setattr(config.backbone, k, "")
        except Exception:
            pass
        try:
            if k in config.backbone:
                config.backbone[k] = ""
        except Exception:
            pass

    # Gợi ý backbone dùng HF SigLIP (để không cần .safetensors local)
    for k, v in [
        ("model_name_or_path", "google/siglip-base-patch16-224"),
        ("hf_model", "google/siglip-base-patch16-224"),
        ("arch", "siglip-base-patch16-224"),
    ]:
        try:
            setattr(config.backbone, k, v)
        except Exception:
            pass
        try:
            config.backbone[k] = v
        except Exception:
            pass

    for k in ["pretrained", "use_hf_weights"]:
        try:
            setattr(config.backbone, k, True)
        except Exception:
            pass
        try:
            config.backbone[k] = True
        except Exception:
            pass

    # Khởi tạo model bình thường
    model = LitTBPS(
        config=config,
        vocab_size=30522,
        pad_token_id=0,
        num_iters_per_epoch=100,
        train_set_length=1,
    )

    state_dict = ckpt["state_dict"]

    # Resize position embedding nếu cần
    for k, v in list(state_dict.items()):
        if "position_embedding.weight" in k:
            model_param = model.state_dict().get(k, None)
            if model_param is not None and v.shape != model_param.shape:
                print(f"⚠️ Resizing {k}: {v.shape} → {model_param.shape}")
                import torch.nn.functional as F
                v = v.unsqueeze(0).permute(0, 2, 1)
                new_v = F.interpolate(v, size=model_param.shape[0], mode="linear", align_corners=False)
                state_dict[k] = new_v.permute(0, 2, 1).squeeze(0)

    msg = model.load_state_dict(state_dict, strict=False)
    print("✅ Model loaded successfully:", msg)
    model.eval().to(DEVICE)
    return model

# ============= ENCODE TEXT (KHÔNG DỊCH, TIẾNG VIỆT TRỰC TIẾP) =============
def encode_text(model: LitTBPS, text: str) -> torch.Tensor:
    text = (text or "").strip()
    if not text:
        raise ValueError("Empty text input!")

    tokenizer = _get_siglip_tokenizer()
    enc = tokenizer(
        text,
        return_tensors="pt",
        truncation=True,
        padding="max_length",
        max_length=64,
    )
    enc = {k: v.to(DEVICE) for k, v in enc.items() if k in ("input_ids", "attention_mask")}

    with torch.no_grad():
        feat = model.get_text_features(enc)   # dùng wrapper của LitTBPS
        feat = torch.nn.functional.normalize(feat, dim=-1)

    print(f"✅ text_feat shape: {feat.shape}, norm={torch.norm(feat, dim=-1).item():.3f}")
    return feat



# ============= TÌM KIẾM TRÊN MẢNG EMBEDDINGS TRUYỀN VÀO (LEGACY) =============
def search_by_text(model, query: str, image_features: np.ndarray, top_k: int = 5, return_scores: bool = False):
    """
    Tìm top-K ảnh gần nhất với query text trên mảng feature truyền vào (đã normalize).
    """
    text_feat = encode_text(model, query)  # (1, D)
    image_feats = torch.tensor(image_features, dtype=torch.float32, device=text_feat.device)  # (N, D)

    sims = cosine_similarity(text_feat, image_feats).squeeze(0)  # (N,)
    topk = torch.topk(sims, k=min(top_k, len(sims)))
    top_indices = topk.indices.cpu().numpy().tolist()
    top_scores = topk.values.cpu().numpy().tolist()

    if return_scores:
        return top_scores, top_indices
    return top_indices


# ===================== FAISS INDEX (ngoài DB) =====================
# — Mục tiêu: Không để vector trong DB; tạo chỉ mục ngoài để tìm nhanh mà không phải load all vào RAM mỗi lần.
try:
    import faiss  # pip install faiss-cpu (hoặc faiss-gpu nếu có CUDA)
    _faiss_ok = True
except Exception as _e:
    print(f"⚠️ FAISS not available: {_e}")
    _faiss_ok = False


def _save_idmap(ids: List[int]):
    IDMAP_PATH.write_text(json.dumps(ids, ensure_ascii=False))


def _load_idmap() -> Optional[List[int]]:
    if not IDMAP_PATH.exists():
        return None
    try:
        return json.loads(IDMAP_PATH.read_text())
    except Exception:
        return None


def has_index_on_disk() -> bool:
    return FAISS_INDEX_PATH.exists() and IDMAP_PATH.exists()


def load_index_from_disk():
    """
    Load FAISS index + id map. Trả về (faiss_index, id_list) hoặc (None, None) nếu chưa có.
    """
    if not _faiss_ok:
        return None, None
    if not has_index_on_disk():
        return None, None
    try:
        index = faiss.read_index(str(FAISS_INDEX_PATH))
        id_list = _load_idmap()
        if not isinstance(id_list, list):
            return None, None
        return index, id_list
    except Exception as e:
        print(f"⚠️ load_index_from_disk failed: {e}")
        return None, None


def build_index_from_db(SessionLocal, models, batch: int = 2048) -> Tuple[Optional[object], Optional[List[int]]]:
    """
    Xây FAISS index từ dữ liệu DB nhưng KHÔNG ghi vector vào DB.
    Nguồn vector:
      - Nếu DacTrung["embedding"] (ảnh-side) đã có → dùng lại.
      - Nếu chưa có embedding ảnh → bỏ qua (hoặc bạn có thể bổ sung pipeline encode ảnh sau).
    Lưu index ra đĩa: persons.index + persons_idmap.json
    """
    if not _faiss_ok:
        print("❌ FAISS not available. Skip building index.")
        return None, None

    from sqlalchemy.orm import Session
    db: Session = SessionLocal()
    persons = db.query(models.NhanDangNguoi).all()

    vecs, ids = [], []
    for p in persons:
        dt = p.DacTrung or {}
        if isinstance(dt, str):
            try:
                dt = json.loads(dt)
            except:
                dt = {}
        emb = dt.get("embedding", None)
        if not emb:
            continue
        arr = np.array(emb, dtype=np.float32).squeeze()
        if arr.ndim != 1:
            continue
        # đảm bảo đã normalize
        n = np.linalg.norm(arr)
        if n == 0:
            continue
        arr = arr / n
        vecs.append(arr)
        ids.append(int(p.IdNhanDangNguoi))

    db.close()

    if not vecs:
        print("⚠️ No embeddings found to build index.")
        return None, None

    feats = np.stack(vecs, axis=0).astype(np.float32)  # (N, D)
    d = feats.shape[1]

    # Dùng Inner Product (cosine sau khi normalize)
    index = faiss.IndexFlatIP(d)
    # có thể swap qua IndexIVFFlat nếu dữ liệu lớn → cần train centroid trước
    index.add(feats)              # add toàn bộ
    faiss.write_index(index, str(FAISS_INDEX_PATH))
    _save_idmap(ids)

    print(f"✅ Built FAISS index: {feats.shape} → {FAISS_INDEX_PATH.name} ; idmap: {len(ids)} ids")
    return index, ids


def search_by_text_indexed(model,
                           query: str,
                           top_k: int = 10) -> List[Tuple[int, float]]:
    """
    Tìm kiếm trên FAISS index đã lưu ngoài DB.
    Trả về list [(IdNhanDangNguoi, score), ...] đã sắp xếp theo độ tương đồng giảm dần.
    """
    if not _faiss_ok:
        raise RuntimeError("FAISS not available. Please install faiss-cpu or faiss-gpu.")

    index, id_list = load_index_from_disk()
    if index is None or id_list is None:
        raise RuntimeError("FAISS index not found. Hãy build index trước (build_index_from_db).")

    # 1) Encode text (Vi)
    q = encode_text(model, query)            # (1, D) normalized
    q_np = q.detach().cpu().numpy().astype(np.float32)

    # 2) FAISS search
    k = min(top_k, len(id_list))
    sims, idxs = index.search(q_np, k)       # sims: (1, k), idxs: (1, k)

    scores = sims[0].tolist()
    indices = idxs[0].tolist()

    results = []
    for pos, (faiss_idx, sc) in enumerate(zip(indices, scores)):
        if faiss_idx < 0 or faiss_idx >= len(id_list):
            continue
        pid = id_list[faiss_idx]
        results.append((pid, float(sc)))
    return results


# ============= SINGLETON PATTERN =============
_model_instance = None
def get_model():
    global _model_instance
    if _model_instance is None:
        _model_instance = load_model()
    return _model_instance
