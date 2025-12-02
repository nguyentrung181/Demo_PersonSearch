# backend/app/ai_model/search_index.py
import os
import json
import time
from pathlib import Path
from typing import List, Tuple, Dict

import numpy as np
import torch
from torch.nn.functional import cosine_similarity

from app.ai_model.person_rlf_infer import get_model, encode_text

# ====== Đường dẫn index đã build ======
BASE_DIR = Path(__file__).resolve().parents[2]   # backend/
INDEX_DIR = BASE_DIR / "app" / "ai_model" / "index"   # trùng với build_index.py
MATRIX_PATH = INDEX_DIR / "matrix.npy"
IDS_PATH = INDEX_DIR / "ids.npy"
META_PATH = INDEX_DIR / "meta.json"

# ====== Biến cache (singleton) ======
_index_cache = {
    "embeds": None,          # np.ndarray (N, D), đã L2-normalize
    "ids": None,             # np.ndarray (N,)
    "meta": None,            # dict
    "mtime": 0               # để hot-reload khi file thay đổi
}

def _normalize_l2(mat: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(mat, axis=1, keepdims=True) + 1e-12
    return mat / norms

def _current_mtime() -> float:
    # max mtime của 3 file => nếu có file cập nhật sẽ reload
    mtimes = []
    for p in (MATRIX_PATH, IDS_PATH, META_PATH):
        if p.exists():
            mtimes.append(p.stat().st_mtime)
    return max(mtimes) if mtimes else 0.0

def load_index(force=False) -> None:
    """Nạp index vào RAM (nếu chưa có hoặc file vừa thay đổi)."""
    global _index_cache
    if not INDEX_DIR.exists():
        raise FileNotFoundError(f"Không thấy thư mục index: {INDEX_DIR}")

    new_mtime = _current_mtime()
    if not force and _index_cache["embeds"] is not None and new_mtime <= _index_cache["mtime"]:
        return  # cache còn mới

    # Load files
    embeds = np.load(MATRIX_PATH)  # (N, D)
    ids = np.load(IDS_PATH)        # (N,)
    meta = {}
    if META_PATH.exists():
        with open(META_PATH, "r", encoding="utf-8") as f:
            meta = json.load(f)

    # L2-normalize 1 lần
    embeds = _normalize_l2(embeds.astype(np.float32))

    _index_cache.update({
        "embeds": embeds,
        "ids": ids,
        "meta": meta,
        "mtime": new_mtime
    })
    print(f"[search_index] Loaded index: {embeds.shape[0]} vectors, dim={embeds.shape[1]}")

def has_index() -> bool:
    return MATRIX_PATH.exists() and IDS_PATH.exists()

def search(query_vi: str, top_k: int = 10) -> List[Dict]:
    """
    Tìm kiếm trong index:
      - Encode query tiếng Việt bằng mSigLIP (không dịch).
      - Tính cosine với ma trận đã normalize.
      - Lấy Top-K: (id, score).
    Trả: List[{ "IdNhanDangNguoi": int, "Score": float, "Rank": int }]
    """
    if not has_index():
        raise RuntimeError("Index chưa tồn tại. Hãy chạy build_index.py trước.")

    load_index()  # đảm bảo đã nạp / hot-reload nếu cần
    embeds = _index_cache["embeds"]  # (N, D)
    ids = _index_cache["ids"]        # (N,)

    # Encode query
    model = get_model()
    with torch.no_grad():
        q = encode_text(model, query_vi)           # (1, D)
        q = torch.nn.functional.normalize(q, dim=-1)

    # Cosine với numpy-matrix: chuyển numpy -> torch (1 lần, device CPU là đủ)
    t_embeds = torch.from_numpy(embeds)  # (N, D)
    sims = cosine_similarity(q, t_embeds)  # (1, N)
    sims = sims.squeeze(0)

    # TopK
    k = min(top_k, sims.shape[0])
    values, indices = torch.topk(sims, k=k, largest=True, sorted=True)

    results = []
    for rank, (score, idx) in enumerate(zip(values.tolist(), indices.tolist()), start=1):
        results.append({
            "IdNhanDangNguoi": int(ids[idx]),
            "Score": float(score),
            "Rank": rank
        })
    return results

if __name__ == "__main__":
    # test nhanh
    if not has_index():
        print("⚠️ Chưa có index. Hãy chạy: python -m app.ai_model.build_index")
    else:
        out = search("người đàn ông áo đen quần đen đeo ba lô", top_k=5)
        print(out)
