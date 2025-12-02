import sys, json, torch, numpy as np
from pathlib import Path

# === Cấu hình đường dẫn ===
BASE_DIR = Path(__file__).resolve().parents[2]
sys.path.append(str(BASE_DIR))

from app.database import SessionLocal
from app.models import models
from app.ai_model.person_rlf_infer import get_model, encode_text

# === Khởi tạo model ===
model = get_model()
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# === Hàm trích mô tả từ DacTrung ===
def get_text_from_dt(dt):
    if isinstance(dt, str):
        try:
            dt = json.loads(dt)
        except:
            return ""
    parts = []
    for k in ("Toc", "PhuKien", "HinhDang", "TrangPhuc"):
        val = dt.get(k)
        if val:
            parts.append(val)
    cap = dt.get("captions") if isinstance(dt, dict) else None
    if cap:
        if isinstance(cap, list):
            parts += cap[:2]
        elif isinstance(cap, str):
            parts.append(cap)
    return " ".join([p for p in parts if p]).strip()

# === Hàm normalize text cơ bản ===
import re, unicodedata
def normalize_text(s):
    if not s:
        return ""
    s = s.lower().strip()
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"[^a-z0-9\u00C0-\u017F\s]", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s

# === Hàm debug tìm kiếm ===
def debug_query(query: str, top_k: int = 10):
    db = SessionLocal()
    persons = db.query(models.NhanDangNguoi).all()
    valid_embeds, infos = [], []

    for p in persons:
        dt = p.DacTrung
        if isinstance(dt, str):
            try:
                dt = json.loads(dt)
            except:
                continue
        emb = dt.get("embedding")
        if not emb:
            continue
        arr = np.array(emb, dtype=np.float32)
        if arr.ndim != 1:
            arr = arr.squeeze()
        valid_embeds.append(arr)
        infos.append({
            "id": p.IdNhanDangNguoi,
            "gioitinh": getattr(p, "GioiTinh", ""),
            "text": get_text_from_dt(dt)
        })

    if not valid_embeds:
        print("⚠️ Không có embedding nào trong DB.")
        return

    image_features = np.stack(valid_embeds)  # (N, D)
    text_feat = encode_text(model, query)
    text_feat = torch.nn.functional.normalize(text_feat, dim=-1)
    image_feats = torch.tensor(image_features, dtype=torch.float32, device=text_feat.device)

    sims = torch.nn.functional.cosine_similarity(text_feat, image_feats)
    sims_np = sims.cpu().numpy().ravel()
    order = sims_np.argsort()[::-1][:top_k]

    print(f"\n🔍 Truy vấn: “{query}”")
    print(f"Top {top_k} kết quả có độ tương đồng cao nhất:\n")

    for i in order:
        info = infos[i]
        print(f"#{i+1:02d} | score = {sims_np[i]:.4f} | ID = {info['id']} | Giới tính = {info['gioitinh']}")
        print(f"    Mô tả: {info['text'][:300]}")
        print("-" * 90)

    db.close()


if __name__ == "__main__":
    # Bạn có thể chỉnh câu truy vấn ở đây
    debug_query("người con trai đi giày mặc áo đen", top_k=10)
