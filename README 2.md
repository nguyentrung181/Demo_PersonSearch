# Hệ Thống Giám Sát Giao Thông Thông Minh

## 📋 Mô tả dự án

Hệ thống giám sát giao thông thông minh là một ứng dụng web full-stack được phát triển để theo dõi, phân tích và báo cáo tình trạng giao thông thông qua camera. Hệ thống bao gồm các chức năng phát hiện vi phạm giao thông, quản lý camera, phân tích dữ liệu và báo cáo thống kê.

## ✨ Tính năng chính

### 🔐 Quản lý người dùng

- Đăng nhập/Đăng ký tài khoản
- Phân quyền người dùng (Admin/User)
- Quản lý tài khoản và cài đặt cá nhân

### 📹 Quản lý camera

- Thêm, sửa, xóa camera
- Cài đặt thông số camera
- Xem stream video trực tiếp
- Theo dõi trạng thái camera

### 🚗 Phát hiện vi phạm

- Phát hiện vi phạm giao thông tự động
- Nhận diện phương tiện và người
- Phân loại loại vi phạm
- Lưu trữ và quản lý vi phạm

### 📊 Phân tích và báo cáo

- Thống kê tình trạng giao thông
- Báo cáo vi phạm theo thời gian
- Phân tích dữ liệu theo khu vực
- Xuất báo cáo PDF

### 🗺️ Quản lý khu vực

- Quản lý camera theo khu vực
- Thống kê theo từng khu vực


## 📦 Cài đặt và chạy

### Yêu cầu hệ thống

- Python 3.8+
- Node.js 16+
- MySQL
- Git

### Bước 1: Clone repository

```bash
git clone git@github.com:congdo20/DATN.git
cd DATN
```

### Bước 2: Cài đặt Backend

```bash
# Di chuyển vào thư mục backend
cd backend

# Tạo môi trường ảo Python
python -m venv .venv

# Kích hoạt môi trường ảo
# Trên Windows:
.venv\Scripts\activate
# Trên macOS/Linux:
source .venv/bin/activate

# Cài đặt dependencies
pip install -r requirements.txt
```

### Bước 3: Cài đặt Frontend

```bash
# Di chuyển vào thư mục frontend
cd ../frontend

# Cài đặt dependencies
npm install
```

### Bước 4: Cấu hình Database

1. Tạo database mới:
    - Chạy file dtb.sql trong phần mềm quản trị cơ sở dữ liệu của bạn
    - Import các file .csv vào bảng tương ứng
2. Cập nhật thông tin kết nối trong `backend/app/database.py`

```bash
cd backend
python -m app.database
```

### Bước 5: Chạy ứng dụng

#### Terminal 1 - Camera Stream Server:

```bash
cd backend
source .venv/bin/activate  # trên MacOS hoặc .venv\Scripts\activate trên Windows
uvicorn camera_server:app --reload --port 8001
```

#### Terminal 2 - Backend API:

```bash
cd backend
source .venv/bin/activate  # hoặc .venv\Scripts\activate trên Windows
uvicorn app.main:app --reload --port 8000
```

#### Terminal 3 - Frontend:

```bash
cd frontend
npm start
```

## 🌐 Truy cập ứng dụng

Sau khi chạy thành công, truy cập các địa chỉ sau:

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **Camera Stream Server**: http://localhost:8001
- **API Documentation**: http://localhost:8000/docs

## 📁 Cấu trúc dự án

```
DATN-Code/
├── backend/                 # Backend API
│   ├── app/
│   │   ├── api/            # API endpoints
│   │   ├── database/       # Database files
│   │   ├── models/         # Database models
│   │   ├── schemas/        # Pydantic schemas
│   │   └── middleware/     # Middleware
│   ├── camera_server.py    # Camera stream server
│   └── requirements.txt    # Python dependencies
├── frontend/               # React frontend
│   ├── src/
│   │   ├── components/     # React components
│   │   ├── pages/          # Page components
│   │   ├── services/       # API services
│   │   └── utils/          # Utility functions
│   └── package.json        # Node.js dependencies
└── README.md
```

## 🔧 Cấu hình

### Biến môi trường Backend

Tạo file `.env` trong thư mục `backend`:

```env
DATABASE_URL=postgresql://username:password@localhost/database_name
SECRET_KEY=your_secret_key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

### Cấu hình Frontend

Cập nhật file `frontend/src/config/api.js` với địa chỉ API backend.

## 📚 API Documentation

### Authentication

- `POST /api/auth/login` - Đăng nhập
- `POST /api/auth/register` - Đăng ký
- `POST /api/auth/logout` - Đăng xuất

### Camera Management

- `GET /api/cameras` - Lấy danh sách camera
- `POST /api/cameras` - Thêm camera mới
- `PUT /api/cameras/{id}` - Cập nhật camera
- `DELETE /api/cameras/{id}` - Xóa camera

### Violations

- `GET /api/violations` - Lấy danh sách vi phạm
- `POST /api/violations` - Thêm vi phạm mới
- `GET /api/violations/reports` - Báo cáo vi phạm

### Analytics

- `GET /api/analytics/traffic` - Thống kê giao thông
- `GET /api/analytics/violations` - Thống kê vi phạm


## 📄 License

Dự án này được phát triển cho mục đích học tập và nghiên cứu.

## 👥 Tác giả

- **Sinh viên** - Nguyễn Công Trình Độ - [GitHub](https://github.com/congdo20)
