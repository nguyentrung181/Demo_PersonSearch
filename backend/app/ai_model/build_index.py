# backend/app/ai_model/build_index.py

import sys, os, json, re
from pathlib import Path
import numpy as np
import torch
from tqdm import tqdm
from sqlalchemy import text as sql_text

# === Cấu hình đường dẫn ===
BASE_DIR = Path(__file__).resolve().parents[2]  # .../backend
sys.path.append(str(BASE_DIR))

from app.database import SessionLocal

# ----------------------------- Tiện ích xử lý JSON "bẩn" -----------------------------

def safe_json_loads(s: str):
    """
    Parse JSON 'bẩn' một cách an toàn.
    Trả về (dict, fixed_str or None). fixed_str là chuỗi đã sửa (nếu sửa được).
    - Hỗ trợ trường hợp nhiều JSON nối nhau theo dòng
    - Hỗ trợ dư dấu " hoặc ' ở cuối
    - Hỗ trợ tìm block {...} đầu tiên bằng regex
    """
    if s is None:
        return None, None

    if isinstance(s, dict):
        return s, None

    if not isinstance(s, str):
        return None, None

    s = s.strip()
    if not s:
        return None, None

    # 1) Nếu có nhiều JSON nối nhau theo dòng -> lấy JSON hợp lệ đầu tiên
    for piece in re.split(r'\r?\n+', s):
        piece = piece.strip()
        if not piece:
            continue
        try:
            return json.loads(piece), piece
        except Exception:
            pass

    # 2) Thử bỏ kí tự thừa phổ biến ở cuối
    candidates = [
        s.rstrip('"').strip(),
        s.rstrip("'").strip(),
        s.strip(" \t\r\n"),
    ]
    for c in candidates:
        try:
            return json.loads(c), c
        except Exception:
            pass

    # 3) Pattern ..."}" -> bỏ dấu " cuối
    if s.endswith('"}'):
        try:
            return json.loads(s[:-1]), s[:-1]
        except Exception:
            pass

    # 4) Regex tìm block {...} đầu tiên
    m = re.search(r'(\{.*\})', s, flags=re.DOTALL)
    if m:
        chunk = m.group(1)
        try:
            return json.loads(chunk), chunk
        except Exception:
            pass

    return None, None


def build_text_from_dactrung(dt: dict) -> str:
    """
    Ưu tiên captions; nếu không có, ghép Toc/PhuKien/HinhDang/TrangPhuc.
    """
    if not isinstance(dt, dict):
        return ""

    # 1) captions
    caps = dt.get("captions")
    if isinstance(caps, list):
        text = ". ".join([c.strip() for c in caps if isinstance(c, str) and c.strip()])
        if text:
            return text
    elif isinstance(caps, str) and caps.strip():
        return caps.strip()

    # 2) fallback: ghép trường chi tiết
    parts = []
    for k in ("Toc", "PhuKien", "HinhDang", "TrangPhuc"):
        v = dt.get(k)
        if isinstance(v, str) and v.strip():
            parts.append(v.strip())
    return ", ".join(parts).strip()


def normalize_text_vi(s: str) -> str:
    """
    Chuẩn hóa rất nhẹ (KHÔNG bỏ dấu để tránh sai màu sắc/ý nghĩa).
    """
    return re.sub(r"\s+", " ", (s or "").strip())


# ----------------------------- Build index -----------------------------
def build_index(batch_size: int = 128, out_path: str | None = None):
    """
    Đọc DacTrung, tạo vector text->image và lưu:
      - person_index.npz:  feats (N,768), ids (N,)
      - person_texts.json: { "<id>": "<text đã dùng để embed>", ... }
    """
    # Lazy-load để tránh crash lúc import
    from app.ai_model.person_rlf_infer import get_model, encode_text

    DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
    MODEL = get_model()

    # Thư mục output
    index_dir = BASE_DIR / "app" / "ai_model" / "index"
    index_dir.mkdir(parents=True, exist_ok=True)

    if out_path is None:
        out_path = str(index_dir / "person_index.npz")
    # NEW: đường dẫn json text
    texts_json_path = index_dir / "person_texts.json"   # NEW

    db = SessionLocal()
    rows = db.execute(sql_text("SELECT IdNhanDangNguoi, DacTrung FROM NhanDangNguoi")).fetchall()

    ids: list[int] = []
    vecs: list[np.ndarray] = []
    id2text: dict[str, str] = {}      # NEW: lưu map id -> text
    bad = 0
    empty_text = 0

    for rid, raw_dt in tqdm(rows, desc="🧱 Building index"):
        if isinstance(raw_dt, dict):
            dt = raw_dt
        else:
            dt, _ = safe_json_loads(raw_dt)

        if not isinstance(dt, dict):
            bad += 1
            continue

        text = build_text_from_dactrung(dt)
        text = normalize_text_vi(text)
        if not text or len(text) < 6:
            empty_text += 1
            continue

        try:
            with torch.no_grad():
                feat = encode_text(MODEL, text)   # encode tiếng Việt trực tiếp
                feat = torch.nn.functional.normalize(feat, dim=-1)
            vec = feat.squeeze().cpu().numpy().astype("float32")
            if vec.ndim != 1:
                vec = vec.reshape(-1)

            rid_int = int(rid)
            ids.append(rid_int)
            vecs.append(vec)
            id2text[str(rid_int)] = text         # NEW: lưu text đã dùng
        except Exception:
            continue

    db.close()

    if not vecs:
        raise RuntimeError("Không tạo được vector nào – kiểm tra dữ liệu DacTrung và encode_text.")

    mat = np.stack(vecs, axis=0)     # (N, 768)
    ids_arr = np.array(ids, dtype=np.int32)

    # Lưu index (npz)
    np.savez(out_path, ids=ids_arr, feats=mat)
    # NEW: Lưu map id -> text để hậu kiểm / rerank lexicon
    with open(texts_json_path, "w", encoding="utf-8") as f:  # NEW
        json.dump(id2text, f, ensure_ascii=False, indent=2)  # NEW

    print(f"✅ Saved index to: {out_path}")
    print(f"✅ Saved texts  to: {texts_json_path}")            # NEW
    print(f"   - N vectors: {len(ids_arr)} | dim: {mat.shape[1]}")
    print(f"   - Bad JSON rows: {bad} | Empty-text rows: {empty_text}")


if __name__ == "__main__":
    build_index(batch_size=128)