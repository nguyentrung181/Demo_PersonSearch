import sys
import os
import json
from pathlib import Path
import torch
import numpy as np
from tqdm import tqdm
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

# === Cấu hình đường dẫn ===
BASE_DIR = Path(__file__).resolve().parents[2]
sys.path.append(str(BASE_DIR))

from app.database import SessionLocal
from app.models import models
from app.ai_model.person_rlf_infer import load_model, encode_text

# === Thư viện dịch ===
from transformers import MarianMTModel, MarianTokenizer

# === Tải model dịch Việt → Anh (Helsinki-NLP) ===
print("🌐 Loading translation model (vi→en)...")
TRANSLATOR_MODEL = "Helsinki-NLP/opus-mt-vi-en"
trans_tokenizer = MarianTokenizer.from_pretrained(TRANSLATOR_MODEL)
trans_model = MarianMTModel.from_pretrained(TRANSLATOR_MODEL)

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
model = load_model()
trans_model = trans_model.to(DEVICE)


def safe_json_parse(data):
    """Parse chuỗi JSON an toàn, trả về dict."""
    if isinstance(data, dict):
        return data
    if isinstance(data, str):
        try:
            return json.loads(data)
        except Exception:
            return {}
    return {}


def translate_vi_to_en(text: str) -> str:
    """Dịch tiếng Việt sang tiếng Anh bằng MarianMT."""
    if not text.strip():
        return text
    try:
        batch = trans_tokenizer([text], return_tensors="pt", truncation=True, padding=True, max_length=512).to(DEVICE)
        translated = trans_model.generate(**batch, max_length=512)
        eng_text = trans_tokenizer.decode(translated[0], skip_special_tokens=True)
        return eng_text
    except Exception as e:
        print(f"[WARN] Dịch thất bại: {e}")
        return text


def build_text_description(person):
    """Tạo mô tả text: ưu tiên captions, nếu không có thì ghép từ đặc trưng."""
    dac_trung = safe_json_parse(person.DacTrung)

    # === ƯU TIÊN 1: captions tự nhiên ===
    captions = dac_trung.get("captions")
    if captions:
        if isinstance(captions, list):
            text_description = ". ".join([c.strip() for c in captions if c.strip()])
        else:
            text_description = str(captions).strip()
    else:
        # === ƯU TIÊN 2: ghép mô tả chi tiết ===
        toc = dac_trung.get("Toc", "")
        phukien = dac_trung.get("PhuKien", "")
        hinhdang = dac_trung.get("HinhDang", "")
        trangphuc = dac_trung.get("TrangPhuc", "")

        gender = ""
        if getattr(person, "GioiTinh", None):
            gt = str(person.GioiTinh).lower()
            if "nam" in gt or "male" in gt:
                gender = "Nam thanh niên"
            elif "nữ" in gt or "nu" in gt or "female" in gt:
                gender = "Nữ thanh niên"
            else:
                gender = "Người"

        parts = [gender, toc, phukien, hinhdang, trangphuc]
        text_description = ", ".join([p for p in parts if p and p.strip()])

    # Làm sạch mô tả
    text_description = (
        text_description.replace("..", ".")
        .replace(" ,", ",")
        .replace("  ", " ")
        .strip()
    )

    return text_description


def generate_embeddings_for_all():
    """Tạo embedding cho tất cả người trong DB bằng mô tả text (dịch sang tiếng Anh trước khi encode)."""
    db: Session = SessionLocal()
    persons = db.query(models.NhanDangNguoi).all()

    updated = 0
    for person in tqdm(persons, desc="🧩 Generating text embeddings"):
        dac_trung = safe_json_parse(person.DacTrung)

        # Bỏ qua nếu đã có embedding hợp lệ
        if "embedding" in dac_trung and isinstance(dac_trung["embedding"], list):
            continue

        text_description_vi = build_text_description(person)

        if not text_description_vi or len(text_description_vi.strip()) < 10:
            print(f"[WARN] Bỏ qua ID={person.IdNhanDangNguoi} vì mô tả không đủ.")
            continue

        # Dịch sang tiếng Anh
        text_description_en = translate_vi_to_en(text_description_vi)

        # Encode mô tả text thành embedding
        try:
            with torch.no_grad():
                feat = encode_text(model, text_description_en)
                feat = torch.nn.functional.normalize(feat, dim=-1)

            dac_trung["embedding"] = feat.squeeze().cpu().numpy().tolist()
            dac_trung["text_description_vi"] = text_description_vi
            dac_trung["text_description_en"] = text_description_en

            person.vi = text_description_vi
            person.en = text_description_en


            print(f"✅ ID={person.IdNhanDangNguoi}: {text_description_vi[:70]} → {text_description_en[:70]}")
        except Exception as e:
            print(f"[ERROR] Encode thất bại ID={person.IdNhanDangNguoi}: {e}")
            continue

        person.DacTrung = dac_trung
        flag_modified(person, "DacTrung")
        db.add(person)
        updated += 1

    db.commit()
    db.close()
    print(f"✅ Hoàn tất: Đã tạo embedding (dịch & encode) cho {updated} người.")


if __name__ == "__main__":
    generate_embeddings_for_all()
