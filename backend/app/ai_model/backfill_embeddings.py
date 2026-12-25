import json
import time
import torch
from sqlalchemy.orm import Session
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

    # slots mô tả
    for k in ("Toc", "PhuKien", "HinhDang", "TrangPhuc"):
        v = dt.get(k)
        if isinstance(v, str) and v.strip():
            parts.append(v.strip())

    # Nếu không có gì, fallback sang field "text"
    if not parts:
        txt = dt.get("text")
        if isinstance(txt, str):
            return txt

    return " ".join(parts)


def main():
    start_all = time.time()

    db: Session = SessionLocal()
    model = get_model()

    persons = db.query(models.NhanDangNguoi) \
            .filter(models.NhanDangNguoi.IdCamera == 42) \
            .all()

    total = len(persons)
    print(f"Found {total} persons")


    embed_count = 0
    cnt_empty = 0
    cnt_plain = 0
    cnt_json_with_emb = 0
    cnt_json_no_emb = 0 
    start_embed = time.time()

    for p in persons:
        raw = p.DacTrung
        if not raw:
            continue

        is_plain_text = False

        # Parse JSON
        if isinstance(raw, str):
            try:
                dt = json.loads(raw)
                if not isinstance(dt, dict):
                    is_plain_text = True
                    txt = raw.strip()
                    dt = {}
            except:
                is_plain_text = True
                txt = raw.strip()
                dt = {}
        elif isinstance(raw, dict):
                cnt_empty += 1 
                dt = raw
        else:
            continue

        # Nếu đã có embedding thì skip
        if not is_plain_text and "embedding" in dt:
            cnt_json_with_emb += 1
            continue

        # Xây full_text mô tả
        if is_plain_text:
            full_text = txt
            cnt_plain += 1
        else:
            full_text = build_full_text(dt)
            cnt_json_no_emb += 1
        if not full_text.strip():
            continue

        # Encode
        with torch.no_grad():
            emb = encode_text(model, full_text).cpu().numpy().reshape(-1).tolist()

        # Lưu lại vào DB
        if is_plain_text:
            new_dt = {"text": full_text, "embedding": emb}
            p.DacTrung = json.dumps(new_dt, ensure_ascii=False)
        else:
            dt["embedding"] = emb
            p.DacTrung = json.dumps(dt, ensure_ascii=False)

        embed_count += 1

    db.commit()
    db.close()

    end_embed = time.time()
    total_time = end_embed - start_all

    print("=======================================")
    print(f"🔹 empty / None DacTrung        : {cnt_empty}")
    print(f"🔹 plain text (VN3K)            : {cnt_plain}")
    print(f"🔹 JSON đã có embedding         : {cnt_json_with_emb}")
    print(f"🔹 JSON chưa có embedding       : {cnt_json_no_emb}")
    print(f"🔥 Tổng số dòng được encode: {embed_count}/{total}")
    print(f"⏱️ Thời gian encode: {end_embed - start_embed:.2f} giây")
    if embed_count > 0:
        print(f"⚡ Trung bình mỗi dòng: {(end_embed - start_embed)/embed_count:.4f} giây")
    print(f"⏱️ Tổng thời gian toàn script: {total_time:.2f} giây")
    print("=======================================")
    print("✅ Done backfilling embeddings!")


if __name__ == "__main__":
    main()

