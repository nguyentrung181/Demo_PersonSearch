import json
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import models


VN3K_CAMERA_ID = 42  # ❗ Nếu IdCamera của VN3K khác thì sửa số này


def main():
    db: Session = SessionLocal()

    persons = (
        db.query(models.NhanDangNguoi)
        .filter(models.NhanDangNguoi.IdCamera == VN3K_CAMERA_ID)
        .all()
    )

    total = len(persons)
    print(f"Found {total} persons for IdCamera = {VN3K_CAMERA_ID}")

    reset_count = 0
    no_embed_count = 0
    parse_fail = 0

    for p in persons:
        raw = p.DacTrung
        if not raw:
            continue

        try:
            dt = json.loads(raw)
        except Exception:
            parse_fail += 1
            continue

        if not isinstance(dt, dict):
            parse_fail += 1
            continue

        if "embedding" in dt:
            dt.pop("embedding", None)
            p.DacTrung = json.dumps(dt, ensure_ascii=False)
            reset_count += 1
        else:
            no_embed_count += 1

    db.commit()
    db.close()

    print("====================================")
    print(f"🔹 Tổng số bản ghi xử lý      : {total}")
    print(f"🔹 Số bản ghi xoá embedding   : {reset_count}")
    print(f"🔹 Số bản ghi không có embed  : {no_embed_count}")
    print(f"🔹 Số bản ghi parse JSON lỗi  : {parse_fail}")
    print("====================================")
    print("✅ Done reset VN3K embeddings")


if __name__ == "__main__":
    main()

