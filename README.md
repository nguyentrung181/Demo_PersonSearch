# Demo_PersonSearch: tìm kiếm người bằng mô tả tiếng Việt

Demo web giám sát đô thị thông minh. Tính năng chính là **tìm người trong ảnh camera bằng câu mô tả tiếng Việt**, ví dụ: "nam, áo khoác đen, đeo ba lô xám". Ứng dụng còn có các trang quản lý camera, phương tiện, vi phạm giao thông và thống kê.

| Thành phần | Công nghệ |
|---|---|
| Mô hình tìm kiếm người (text → image) | mSigLIP (`google/siglip-base-patch16-256-multilingual`) fine-tune trên VN3K tiếng Việt, mã huấn luyện ở `PERSON_RLF/` |
| Backend | FastAPI, SQLAlchemy, MySQL 8, FAISS (`IndexFlatIP`, cosine) |
| Frontend | React 18 (Create React App), MUI 7, Leaflet, axios |
| Triển khai | nginx phục vụ bản build React và proxy API sang uvicorn |

## Cấu trúc thư mục

```
.
├── PERSON_RLF/                 # Mã huấn luyện/đánh giá mô hình text-based person search (Lightning + Hydra)
│   ├── config/                 #   cấu hình Hydra: backbone, dataset (cuhk_pedes, vn3k_vi/en/mixed), loss, optimizer...
│   ├── model/                  #   SigLIP/CLIP (bản sửa từ HF) + build backbone
│   ├── data/                   #   dataset CUHK-PEDES, ICFG-PEDES, RSTPReid, VN3K
│   ├── lightning_models.py     #   LitTBPS (được backend import trực tiếp khi suy luận)
│   ├── trainer.py / test.py    #   huấn luyện / đánh giá
│   ├── prepare_checkpoints.py  #   tải mSigLIP gốc về m_siglip_checkpoints/
│   └── pyproject.toml, uv.lock #   môi trường huấn luyện (uv)
├── backend/
│   ├── app/
│   │   ├── main.py             # FastAPI app, mount /images và /videos
│   │   ├── database.py         # SQLAlchemy engine, đọc biến DB_* từ backend/.env
│   │   ├── models/models.py    # ORM: KhuVuc, Camera, Anh, NhanDangNguoi, PhuongTien, ViPham...
│   │   ├── schemas/schemas.py  # Pydantic schemas
│   │   ├── api/                # routers: users, cameras, areas, vehicles, violations, traffic
│   │   │   └── detection/      #   detect_persons (tìm người bằng AI), detect_vehicles
│   │   ├── ai_model/
│   │   │   ├── person_rlf_infer.py     # nạp checkpoint, encode text, build/search FAISS index
│   │   │   ├── backfill_embeddings.py  # tạo embedding cho NhanDangNguoi.DacTrung trong DB
│   │   │   ├── build_faiss_index.py    # dựng index FAISS từ DB → ai_model/index/
│   │   │   └── index/                  # persons.index + persons_idmap.json (không có trong repo)
│   │   ├── database/           # CSV seed + connection.py (LOAD DATA từ CSV)
│   │   ├── models/dtb*.sql     # các phiên bản schema MySQL
│   │   ├── Images/             # ảnh (không có trong repo)
│   │   └── videos/             # video camera (không có trong repo)
│   ├── import_vn3k_to_db.py    # nạp caption VN3K (JSON) vào bảng Anh + NhanDangNguoi
│   ├── add_vn72_data.py        # nạp bộ VN72 (app/images/vn72.json)
│   ├── camera_server.py        # server stream webcam (cổng 8001), tuỳ chọn
│   ├── requirements.txt        # danh sách gói gốc (thiếu torch/transformers/faiss)
│   └── requirements-lock.txt   # pip freeze đầy đủ của venv đang chạy trên server
├── frontend/                   # React app (src/components/pages: Persons, Vehicles, Traffic, Analytics, admin/...)
├── deploy/nginx_datn.conf      # cấu hình nginx mẫu
└── uvicorn_restart_cmd.txt     # lệnh chạy uvicorn trên server
```

## Luồng tìm kiếm người

1. **Dữ liệu.** Mỗi ảnh người là một dòng trong bảng `Anh`, có đường dẫn dạng `/images/...`. Mô tả của người đó nằm ở `NhanDangNguoi.DacTrung`, dưới dạng JSON chứa `captions`, các trường mô tả, hoặc `text`.
2. **Embedding.** `backfill_embeddings.py` ghép mô tả thành câu, encode bằng text encoder của mô hình đã fine-tune, rồi ghi vector đã chuẩn hoá vào `DacTrung["embedding"]`.
3. **Index.** `build_faiss_index.py` đọc toàn bộ embedding và dựng `faiss.IndexFlatIP`. Kết quả lưu ra `ai_model/index/persons.index` và `persons_idmap.json`, ánh xạ vị trí trong index sang `IdNhanDangNguoi`.
4. **Truy vấn.** Frontend gọi `GET /detect_persons/get/feature/{mô tả}?limit=K`.
   - Backend encode câu truy vấn bằng tokenizer mSigLIP (`max_length=64`) và lấy top-K từ FAISS.
   - Sau đó backend lấy bản ghi người, ảnh và camera từ MySQL, trả về đúng thứ tự top-K.

Checkpoint đang dùng là `epoch=56-val_score=49.15.ckpt`. Cấu hình lưu trong checkpoint:

| Mục | Giá trị |
|---|---|
| Dataset | `VN3K_VI` |
| Backbone | mSigLIP base patch16 |
| Ảnh vào | 256×256 |
| Text | `max_length` 64, vocab 250k |
| Loss | NITC + MVS + SS |
| Huấn luyện | bf16-mixed, batch 8 × accumulate 8, 60 epoch (checkpoint ở epoch 56) |

## Môi trường đã kiểm chứng trên server

| Thành phần | Phiên bản |
|---|---|
| Hệ điều hành | Ubuntu 24.04.2 |
| GPU | RTX 4070, driver 580 |
| Python (backend) | 3.12.3 |
| PyTorch | torch 2.9.1 (CUDA 12.8), torchvision 0.24.1 |
| Thư viện chính | transformers 4.57.3, faiss-cpu 1.13.0, lightning 2.6.0 |
| Web | fastapi 0.115.12, uvicorn 0.34.2, SQLAlchemy 2.0.40, PyMySQL 1.1.1 |
| Node | 18.0.0, npm 8.6.0 |
| MySQL | 8.0 |

## File không có trong repo

| Thứ cần có | Đặt vào |
|---|---|
| Checkpoint fine-tune `epoch=56-val_score=49.15.ckpt` (2,2 GB) | thư mục gốc repo (`person_rlf_infer.py` → `MODEL_CKPT`) |
| mSigLIP gốc (`model.safetensors`, tokenizer, config) | `PERSON_RLF/m_siglip_checkpoints/` **và** `backend/m_siglip_checkpoints/` |
| Ảnh | `backend/app/Images/` (nginx phục vụ `/images/` từ `Images/images/`) |
| Video camera | `backend/app/videos/video/` |
| FAISS index | `backend/app/ai_model/index/` (hoặc dựng lại, xem bước 4 bên dưới) |
| Dump MySQL đầy đủ (7.302 ảnh, 7.293 người kèm embedding) | dùng ở bước 2 |
| Caption VN3K `data_captions_vn3k.json` | dùng cho `import_vn3k_to_db.py` |

mSigLIP gốc có thể tải lại bằng lệnh `cd PERSON_RLF && uv run prepare_checkpoints.py`, rồi chép sang `backend/`. Tokenizer được nạp từ `PERSON_RLF/m_siglip_checkpoints`.

## Cài đặt và chạy

### 1. Backend

```bash
cd backend
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements-lock.txt   # đúng phiên bản đang chạy; torch 2.9.1 trên PyPI (Linux) là bản CUDA 12.8
```

Ghi chú về việc cài đặt:
- `requirements-lock.txt` có cả vài gói desktop không cần cho server, như `labelImg`, `PyQt5`, `python-vlc`. Nếu cài lỗi, có thể bỏ các gói này.
- Máy không có GPU vẫn chạy được, vì backend tự dùng CPU khi không có CUDA.
- Trên Windows, cài torch theo hướng dẫn ở pytorch.org trước, rồi mới cài phần còn lại.

### 2. Cơ sở dữ liệu MySQL

Backend đọc `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD` và `DB_NAME` từ `backend/.env`.

**Cách A (khuyến nghị): khôi phục dump đầy đủ.** Dump đã có sẵn embedding nên dùng được ngay.

```bash
mysql -u root -p -e "CREATE DATABASE sigM_ps CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
gunzip -c sigM_ps_dump.sql.gz | mysql -u root -p sigM_ps
```

**Cách B: tạo từ đầu.** Chạy một file schema trong `backend/app/models/`. Ví dụ, `dtb9.sql` tạo database `SMARTCITY1`. Sau đó nạp dữ liệu bằng một trong ba cách sau:
- nạp CSV seed trong `backend/app/database/`;
- dùng `backend/app/seed/seed.py`;
- nạp caption VN3K bằng `import_vn3k_to_db.py`. Script này có hằng số `JSON_PATH` và thông tin DB viết cứng ở đầu file, cần sửa trước khi chạy.

### 3. Model

Đặt checkpoint và các thư mục `m_siglip_checkpoints/` vào đúng vị trí như bảng ở trên.

### 4. Embedding và FAISS index

Chỉ cần làm bước này khi DB chưa có embedding hoặc khi chưa có index. Chạy từ thư mục `backend/`:

```bash
python -m app.ai_model.backfill_embeddings   # ghi embedding vào NhanDangNguoi.DacTrung (bỏ qua dòng đã có)
python -m app.ai_model.build_faiss_index     # → app/ai_model/index/persons.index + persons_idmap.json
```

Muốn encode lại dữ liệu VN3K thì chạy `python -m app.ai_model.reset_vn3k_embeddings` trước. Script này xoá embedding của các người thuộc camera VN3K (`VN3K_CAMERA_ID = 42` trong script).

### 5. Chạy API

```bash
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Tài liệu API xem tại `http://127.0.0.1:8000/docs`. Model chỉ được nạp ở lần tìm kiếm đầu tiên.

Server stream webcam là tuỳ chọn: `uvicorn camera_server:app --port 8001`.

### 6. Frontend

```bash
cd frontend
npm ci            # dùng package-lock.json
npm start         # dev, cổng 3000
npm run build     # bản production → frontend/build/
```

Hầu hết request đi qua `src/config/api.js`, có `baseURL = process.env.REACT_APP_API_URL || ""`. Tức là mặc định frontend gọi API cùng origin với trang.
- **Khi dev:** đặt `REACT_APP_API_URL=http://127.0.0.1:8000` trong `frontend/.env`.
- **Khi chạy production:** nginx proxy các đường dẫn API sang cổng 8000, nên không cần đặt biến này.
- **Ngoại lệ:** một vài trang dùng `REACT_APP_API_HOST`/`REACT_APP_API_PORT`, riêng `AnalyticsPage` gọi thẳng `http://127.0.0.1:8000`.

### 7. Triển khai bằng nginx

Bản demo trên server chạy theo cách này. Sửa các placeholder trong `deploy/nginx_datn.conf`, chép vào `/etc/nginx/sites-enabled/`, rồi chạy `nginx -s reload`.
- nginx phục vụ `frontend/build/` và ảnh `/images/`.
- Các prefix `users`, `detect_persons`, `detect_vehicles`, `cameras`, `violations`, `traffic`, `docs` và `videos` được proxy sang uvicorn.
- `/areas` chưa có trong regex proxy. Nếu trang nào cần gọi API này, phải thêm vào.

## API chính

| Nhóm | Endpoint |
|---|---|
| Tìm người | `GET /detect_persons/get/feature/{mô tả}?limit=K` (AI); `GET /detect_persons/get/caption/{keyword}`; `PUT /detect_persons/put/id/{id}` (độ tin cậy) |
| Người dùng | `/users/get`, `/users/post`, `/users/put/...`, `/users/delete/...` |
| Camera, khu vực | `/cameras/...`, `/areas/...` |
| Phương tiện | `/vehicles/...`, `/detect_vehicles/...` |
| Vi phạm, giao thông | `/violations/...` (lọc theo camera, loại, trạng thái, khoảng thời gian), `/traffic/...` |

Danh sách đầy đủ xem tại `/docs`.

## Huấn luyện lại mô hình (PERSON_RLF)

```bash
cd PERSON_RLF
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync                                  # theo uv.lock
uv run prepare_checkpoints.py            # mSigLIP gốc → m_siglip_checkpoints/
# đặt dataset (CUHK-PEDES / VN3K) vào thư mục PERSON_RLF, xem setup.sh và PERSON_RLF/README.md
# ví dụ: huấn luyện trên VN3K tiếng Việt (cùng dataset, ảnh vào và số epoch với checkpoint đang dùng)
uv run trainer.py -cn m_siglip img_size_str="'(256,256)'" dataset=vn3k_vi loss.softlabel_ratio=0.0 trainer.max_epochs=60
```

`PERSON_RLF/README.md` có thêm các lệnh huấn luyện với TBPS hoặc IRRA trên CUHK-PEDES và kết quả các thí nghiệm. `run.sh` chạy lần lượt một danh sách lệnh lấy từ file, ví dụ `10_folds_run.txt` hoặc `ablation_2.txt`.

## Lưu ý

- `backend/.env`, `frontend/.env` và `import_vn3k_to_db.py` chứa thông tin đăng nhập DB và JWT secret thật. Khi triển khai ở nơi khác, hãy thay các giá trị này.
- Một số script cũ còn đường dẫn Windows viết cứng, như `backend/app/database/connection.py`.
- `README 2.md` là README gốc của đồ án (hệ thống giám sát giao thông), giữ lại để tham khảo.
