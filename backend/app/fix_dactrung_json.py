import sys, os, json
from pathlib import Path
from sqlalchemy import text as sql_text

BASE_DIR = Path(__file__).resolve().parents[2]  # .../backend
sys.path.append(str(BASE_DIR))

from app.database import SessionLocal
from app.ai_model.build_index import safe_json_loads  # đã có sẵn

def main():
    db = SessionLocal()
    rows = db.execute(sql_text("SELECT IdNhanDangNguoi, DacTrung FROM NhanDangNguoi")).fetchall()

    fixed = 0
    skipped = 0

    for rid, raw_dt in rows:
        if raw_dt is None:
            skipped += 1
            continue

        # luôn coi là string
        raw = str(raw_dt)

        dt, fixed_str = safe_json_loads(raw)
        if dt is None:
            print(f"[SKIP] Id={rid} JSON quá bẩn, không sửa được: {raw[:120]}...")
            skipped += 1
            continue

        # Lưu lại JSON sạch
        clean_json = json.dumps(dt, ensure_ascii=False)
        db.execute(
            sql_text("UPDATE NhanDangNguoi SET DacTrung = :v WHERE IdNhanDangNguoi = :id"),
            {"v": clean_json, "id": rid},
        )
        fixed += 1

    db.commit()
    db.close()
    print(f"✅ Fixed rows: {fixed}, skipped: {skipped}")

if __name__ == "__main__":
    main()
