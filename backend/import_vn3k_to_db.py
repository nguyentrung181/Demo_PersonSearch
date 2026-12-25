import json
import pymysql
from tqdm import tqdm

# ==== CẤU HÌNH ====
JSON_PATH = "/mnt/data/trungnguyenbk/data_captions_vn3k.json"
DB_HOST = "127.0.0.1"
DB_USER = "sigM_ps_user"
DB_PASSWORD = "4R?5Y*Sr8qU7"   # <-- sửa
DB_NAME = "sigM_ps"
ID_CAMERA_VN3K = 42                      # <-- sửa theo IdCamera bạn vừa tạo
# ===================

# 1) Đọc JSON
with open(JSON_PATH, "r", encoding="utf-8") as f:
    data = json.load(f)

print(f"Loaded {len(data)} entries from JSON")

# 2) Kết nối MySQL
conn = pymysql.connect(
    host=DB_HOST,
    user=DB_USER,
    password=DB_PASSWORD,
    database=DB_NAME,
    charset="utf8mb4"
)
cursor = conn.cursor()

# 3) PASS 1: insert vào bảng Anh + build map file_path -> IdAnh
sql_insert_anh = """
    INSERT INTO Anh (IdCamera, ThoiGian, DuongDan, KichThuoc)
    VALUES (%s, NOW(), %s, %s)
"""

file_to_idanh = {}

for item in tqdm(data, desc="Insert into Anh"):
    file_path = item.get("file_path")
    # Nếu cần, có thể prepend '/images/persons/' ở đây
    duong_dan = file_path
    kich_thuoc = None  # chưa quan tâm

    cursor.execute(sql_insert_anh, (ID_CAMERA_VN3K, duong_dan, kich_thuoc))
    id_anh = cursor.lastrowid
    file_to_idanh[file_path] = id_anh

conn.commit()
print(f"Inserted {len(file_to_idanh)} rows into Anh")

# 4) PASS 2: insert vào bảng NhanDangNguoi
sql_insert_ndn = """
    INSERT INTO NhanDangNguoi
    (Tuoi, GioiTinh, DacTrung, IdAnh, IdCamera, ViTri, DoTinCay)
    VALUES (%s, %s, %s, %s, %s, %s, %s)
"""

for item in tqdm(data, desc="Insert into NhanDangNguoi"):
    file_path = item.get("file_path")
    captions = item.get("captions", ["", ""])
    dac_trung = " ".join(captions)  # 2 câu dính lại

    id_anh = file_to_idanh.get(file_path)
    if id_anh is None:
        continue  # an toàn, nhưng bình thường sẽ không xảy ra

    cursor.execute(sql_insert_ndn, (
        None,              # Tuoi
        None,              # GioiTinh
        dac_trung,         # DacTrung
        id_anh,            # IdAnh (FK -> Anh)
        ID_CAMERA_VN3K,    # IdCamera
        None,              # ViTri
        None               # DoTinCay
    ))

conn.commit()
cursor.close()
conn.close()
print("DONE: inserted into NhanDangNguoi")

