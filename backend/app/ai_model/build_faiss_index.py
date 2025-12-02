# build_faiss_index.py (chạy 1 lần hoặc khi cần rebuild)
from app.database import SessionLocal
from app.models import models
from app.ai_model.person_rlf_infer import build_index_from_db

if __name__ == "__main__":
    build_index_from_db(SessionLocal, models)
