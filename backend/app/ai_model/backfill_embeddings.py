# scripts/backfill_embeddings.py
import json
from sqlalchemy.orm import Session
import torch
from sqlalchemy.orm.attributes import flag_modified
from app.database import SessionLocal
from app.models import models
from app.ai_model.person_rlf_infer import get_model, encode_text

def build_full_text(dt: dict) -> str:
    parts = []
    # captions
    caps = dt.get("captions")
    if isinstance(caps, list):
        parts.extend([c for c in caps if isinstance(c, str)])
    elif isinstance(caps, str):
        parts.append(caps)

    # các slot mô tả
    for k in ("Toc", "PhuKien", "HinhDang", "TrangPhuc"):
        v = dt.get(k)
        if isinstance(v, str) and v.strip():
            parts.append(v.strip())

    return " ".join(parts)

def main():
    db: Session = SessionLocal()
    model = get_model()

    persons = db.query(models.NhanDangNguoi).all()
    print(f"Found {len(persons)} persons")

    for p in persons:
        dt = p.DacTrung
        if not dt:
            continue

        if isinstance(dt, str):
            try:
                dt = json.loads(dt)
            except Exception:
                continue

        # nếu đã có embedding rồi thì bỏ qua (tránh encode lại nhiều lần)
        if "embedding" in dt:
            continue

        full_text = build_full_text(dt)
        if not full_text.strip():
            continue

        with torch.no_grad():
            emb = encode_text(model, full_text).cpu().numpy().reshape(-1).tolist()

        dt["embedding"] = emb
        p.DacTrung = json.dumps(dt, ensure_ascii=False)   # ⭐ Quan trọng



    db.commit()
    db.close()
    print("✅ Done backfilling embeddings")

if __name__ == "__main__":
    main()
