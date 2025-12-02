# backend/app/ai_model/index_store.py
from pathlib import Path
import numpy as np

BASE_DIR = Path(__file__).resolve().parents[2]
# Nếu bạn giữ file trong 'indx', đổi 'index' -> 'indx' ở dòng dưới
INDEX_PATH = BASE_DIR / "app" / "ai_model" / "index" / "person_index.npz"

_feats = None
_ids = None

def load_index():
    """
    Trả về:
      - feats: np.ndarray (N, D) đã L2-normalize
      - ids  : np.ndarray (N,) int32, IdNhanDangNguoi
    """
    global _feats, _ids
    if _feats is None:
        if not INDEX_PATH.exists():
            raise FileNotFoundError(f"Không tìm thấy index: {INDEX_PATH}")
        data = np.load(INDEX_PATH)
        _ids = data["ids"].astype(np.int32)
        _feats = data["feats"].astype(np.float32)

        # Bảo đảm đã normalize
        norms = np.linalg.norm(_feats, axis=1, keepdims=True)
        _feats = _feats / np.clip(norms, 1e-6, None)
        print(f"🔎 Loaded NPZ index: feats={_feats.shape}, ids={_ids.shape}")
    return _feats, _ids


def search_np(q_vec: np.ndarray, top_k: int = 10):
    """
    q_vec: (1, D) float32, đã L2-normalize (hoặc sẽ normalize tại đây).
    Trả về: (top_ids, top_scores)
    """
    feats, ids = load_index()

    # Normalize truy vấn (đề phòng)
    q = q_vec.astype(np.float32)
    q = q / np.clip(np.linalg.norm(q, axis=1, keepdims=True), 1e-6, None)

    # Cosine = dot vì đã normalize
    sims = feats @ q.T        # (N, 1)
    sims = sims.ravel()       # (N,)

    k = min(top_k, sims.shape[0])
    if k <= 0:
        return np.array([], dtype=np.int32), np.array([], dtype=np.float32)

    # Top-k nhanh + giữ thứ tự giảm dần
    idx = np.argpartition(-sims, k-1)[:k]
    idx = idx[np.argsort(-sims[idx])]

    return ids[idx], sims[idx]
