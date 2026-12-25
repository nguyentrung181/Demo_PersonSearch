from fastapi import APIRouter, Depends, HTTPException, status, Path, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from app.database import SessionLocal
from app.models import models
from app.schemas import schemas
from datetime import datetime
from sqlalchemy import or_, func, cast, String, and_
from sqlalchemy.orm import joinedload, load_only, defer
from rapidfuzz import fuzz
import re
import json

import numpy as np
import torch

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

router = APIRouter(
    prefix="/detect_persons",
    tags=["DetectPersons"]
)

# Dependency để lấy session database
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

from sqlalchemy.orm import selectinload

@router.get("/get", response_model=List[schemas.NhanDangNguoi], response_model_exclude_none=True)
def get_all_persons(skip: int = 0, limit: int = 10, db: Session = Depends(get_db)):
    q = (
        db.query(models.NhanDangNguoi)
        .options(
            selectinload(models.NhanDangNguoi.anh)
            .selectinload(models.Anh.camera)
        )
        .offset(skip)
        .limit(limit)
    )
    return q.all()


@router.get("/get/id/{detect_person_id}", response_model=schemas.NhanDangNguoi, response_model_exclude_none=True)
def get_person(detect_person_id: int, db: Session = Depends(get_db)):
    person = (
        db.query(models.NhanDangNguoi)
        .options(
            selectinload(models.NhanDangNguoi.anh)
            .selectinload(models.Anh.camera)
        )
        .filter(models.NhanDangNguoi.IdNhanDangNguoi == detect_person_id)
        .first()
    )
    if not person:
        raise HTTPException(status_code=404, detail="Không tìm thấy người")
    return person

# @router.get("/get/search/{term}", response_model=List[schemas.NhanDangNguoi])
# def search_detected_persons(term: str, db: Session = Depends(get_db)):
#     term_lower = term.lower()

#     persons = db.query(models.NhanDangNguoi).all()
#     filtered = []
#     for p in persons:
#         dac_trung = p.DacTrung or {}  # Nếu DacTrung là JSON/dict
#         if (
#             term_lower in (dac_trung.get('TrangPhuc', '') or '').lower()
#             or term_lower in (dac_trung.get('PhuKien', '') or '').lower()
#             or term_lower in (dac_trung.get('Toc', '') or '').lower()
#             or term_lower in (dac_trung.get('HinhDang', '') or '').lower()
#             or term_lower in (p.GioiTinh or '').lower()
#             or term_lower in str(p.Tuoi)
#         ):
#             filtered.append(p)

#     return filtered



# @router.get("/get/person/search", response_model=List[schemas.NhanDangNguoi])
# def search_persons(
#     min_age: Optional[int] = Query(None, description="Tuổi tối thiểu (inclusive)"),
#     max_age: Optional[int] = Query(None, description="Tuổi tối đa (inclusive)"),
#     gender: Optional[schemas.GioiTinhEnum] = Query(None, description="Giới tính (Nam, Nu, Khac)"),
#     keyword: Optional[str] = Query(None, description="Từ khóa tìm kiếm trong các đặc trưng (TrangPhuc, PhuKien, Toc, HinhDang)"),
#     db: Session = Depends(get_db)
# ):
#     query = db.query(models.NhanDangNguoi)
#     conditions = []

#     # Điều kiện tìm kiếm theo độ tuổi
#     if min_age is not None:
#         conditions.append(models.NhanDangNguoi.Tuoi >= min_age)
#     if max_age is not None:
#         conditions.append(models.NhanDangNguoi.Tuoi <= max_age)

#     # Điều kiện tìm kiếm theo giới tính
#     if gender is not None:
#         # FastAPI sẽ tự động chuyển đổi chuỗi từ query parameter sang enum (nếu schema.GioiTinhEnum được định nghĩa đúng)
#         conditions.append(func.lower(models.NhanDangNguoi.GioiTinh) == gender.value.lower())

#     # Điều kiện tìm kiếm theo từ khóa trong các đặc trưng
#     if keyword:
#         lower_keyword = keyword.lower()
#         feature_conditions = or_(
#             func.lower(func.json_extract(models.NhanDangNguoi.DacTrung, "$.TrangPhuc")).like(f"%{lower_keyword}%"),
#             func.lower(func.json_extract(models.NhanDangNguoi.DacTrung, "$.PhuKien")).like(f"%{lower_keyword}%"),
#             func.lower(func.json_extract(models.NhanDangNguoi.DacTrung, "$.Toc")).like(f"%{lower_keyword}%"),
#             func.lower(func.json_extract(models.NhanDangNguoi.DacTrung, "$.HinhDang")).like(f"%{lower_keyword}%")
#         )
#         conditions.append(feature_conditions)

#     # Áp dụng tất cả các điều kiện nếu có
#     if conditions:
#         query = query.filter(and_(*conditions))

#     persons = query.all()

#     # Trả về danh sách, có thể là rỗng
#     return persons


@router.get("/get/old/{detect_person_old}", response_model=List[schemas.NhanDangNguoi])
def get_person_by_old(detect_person_old: int, db: Session = Depends(get_db)):
    persons = db.query(models.NhanDangNguoi).filter(models.NhanDangNguoi.Tuoi == detect_person_old).all()
    if not persons:
        raise HTTPException(status_code=404, detail="Không tìm thấy người với độ tuổi này")
    return persons

@router.get("/get/sex/{detect_person_sex}", response_model=List[schemas.NhanDangNguoi])
def get_person_by_sex(detect_person_sex: str, db: Session = Depends(get_db)):
    persons = db.query(models.NhanDangNguoi).filter(models.NhanDangNguoi.GioiTinh == detect_person_sex).all()
    if not persons:
        raise HTTPException(status_code=404, detail="Không tìm thấy người với giới tính này")
    return persons

@router.get("/get/location/{detect_person_location}", response_model=List[schemas.NhanDangNguoi])
def get_person_by_location(detect_person_location: str, db: Session = Depends(get_db)):
    persons = db.query(models.NhanDangNguoi).filter(models.NhanDangNguoi.ViTri.like(f"%{detect_person_location}%")).all()
    if not persons:
        raise HTTPException(status_code=404, detail="Không tìm thấy người ở vị trí này")
    return persons

def extract_age_range(text: str):
    """Trích xuất khoảng tuổi từ chuỗi, ví dụ: 'từ 25 đến 35' hoặc '30-40'."""
    matches = re.findall(r"(\d{1,3})\D+(\d{1,3})", text)
    if matches:
        return int(matches[0][0]), int(matches[0][1])
    return None

# @router.get("/get/feature/{detect_person_feature}", response_model=List[schemas.NhanDangNguoi])
# def get_person_by_feature(detect_person_feature: str, db: Session = Depends(get_db)):
#     all_persons = db.query(models.NhanDangNguoi).all()
#     query = detect_person_feature.lower().strip()

#     age_range = extract_age_range(query)
#     filtered = []

#     for p in all_persons:
#         dac_trung = p.DacTrung or {}
#         match_score = 0

#         description = " ".join([
#             dac_trung.get("TrangPhuc", ""),
#             dac_trung.get("PhuKien", ""),
#             dac_trung.get("Toc", ""),
#             dac_trung.get("HinhDang", ""),
#             p.GioiTinh or ""
#         ]).lower()

#         score = fuzz.partial_ratio(query, description)

#         if score >= 60:
#             match_score += score

#         if age_range:
#             min_age, max_age = age_range
#             if p.Tuoi and min_age <= p.Tuoi <= max_age:
#                 match_score += 100

#         elif str(p.Tuoi) in query:
#             match_score += 50

#         if match_score > 60:
#             filtered.append(p)

#     return filtered


# @router.get("/get/feature/{detect_person_feature}", response_model=List[schemas.NhanDangNguoi])
# def get_person_by_feature(
#     detect_person_feature: str, 
#     db: Session = Depends(get_db),
#     limit: int = Query(10, ge=1, description="Giới hạn số lượng kết quả trả về")
# ):
#     all_persons = db.query(models.NhanDangNguoi).all()
#     query = detect_person_feature.lower().strip()
    
#     filtered_persons = []

#     for p in all_persons:
#         dac_trung = p.DacTrung or {}
#         captions = dac_trung.get("captions", [])
        
#         if isinstance(captions, str):
#             try:
#                 captions = json.loads(captions)
#             except json.JSONDecodeError:
#                 captions = []
        
#         if not isinstance(captions, list):
#             captions = []

#         searchable_text = " ".join(captions).lower()
#         if p.GioiTinh:
#             searchable_text += f" {p.GioiTinh.lower()}"
#         if p.Tuoi is not None:
#             searchable_text += f" {p.Tuoi}"

#         score = fuzz.partial_ratio(query, searchable_text)

#         if score >= 80:
#             filtered_persons.append(p)

#     if not filtered_persons:
#          raise HTTPException(status_code=404, detail="Không tìm thấy người với mô tả này")

#     return filtered_persons[:limit]


# detect_persons.py
from sqlalchemy import or_, func
import re, json
import numpy as np
import torch
from sqlalchemy.orm import joinedload
from typing import List
from fastapi import HTTPException, Query, Depends
from sqlalchemy.orm import Session
from app.ai_model.person_rlf_infer import get_model, encode_text, search_by_text_indexed

from app.models import models
from app.schemas.schemas import NhanDangNguoiSearchOut
from app.database import SessionLocal
from app.ai_model.person_rlf_infer import get_model, encode_text
from app.ai_model.index_store import load_index

router = APIRouter(
    tags=["Detect persons"],
)

COLOR_LEXICON = {
    "đen":   ["đen", "màu đen", "đen tuyền", "black"],
    "trắng": ["trắng", "màu trắng", "white"],
    "xanh":  ["xanh", "màu xanh", "xanh dương", "xanh lá", "blue", "green"],
    "đỏ":    ["đỏ", "màu đỏ", "red"],
    "vàng":  ["vàng", "màu vàng", "yellow"],
    "xám":   ["xám", "màu xám", "ghi", "xanh ghi", "gray", "grey"],
}

CLOTH_LEXICON = [
    "áo", "áo phông", "áo khoác", "áo sơ mi", "sơ mi",
    "quần", "quần jean", "quần bò", "váy", "váy maxi",
    "giày", "giầy", "dép", "mũ", "nón", "ba lô", "túi xách"
]


def _extract_keywords_vi(q: str):
    """Tách màu + loại trang phục từ câu truy vấn tiếng Việt."""
    ql = (q or "").lower()
    colors = set()
    for base, variants in COLOR_LEXICON.items():
        if any(v in ql for v in variants):
            colors.add(base)
    clothes = [w for w in CLOTH_LEXICON if w in ql]
    return list(colors), clothes


def _safe_get_text_from_dt(dt) -> str:
    """
    Gom captions + các field Toc / PhuKien / HinhDang / TrangPhuc
    thành 1 chuỗi text để match keyword.
    """
    if isinstance(dt, str):
        try:
            dt = json.loads(dt)
        except Exception:
            return ""

    if not isinstance(dt, dict):
        return ""

    parts = []

    caps = dt.get("captions")
    if isinstance(caps, list):
        parts.extend([c for c in caps if isinstance(c, str)])
    elif isinstance(caps, str):
        parts.append(caps)

    for k in ("Toc", "PhuKien", "HinhDang", "TrangPhuc"):
        v = dt.get(k)
        if isinstance(v, str) and v.strip():
            parts.append(v.strip())

    return " ".join(parts).lower()

import re

def _extract_pairs(query: str):
    """Trích màu + loại trang phục và tạo regex match theo từng cặp."""
    colors, clothes = _extract_keywords_vi(query)
    pairs = []

    for c in colors:
        for cl in clothes:
            # tạo regex: "áo .* đen"
            pattern = rf"{cl}[^.,;]*{c}"
            pairs.append(pattern)

    return pairs


def _rerank_by_keywords(query: str, persons: List["NhanDangNguoiSearchOut"]):
    colors, clothes = _extract_keywords_vi(query)
    pairs = _extract_pairs(query)

    if not colors and not clothes:
        return persons  # không có keyword → bỏ qua

    scored = []

    for p in persons:
        dt_text = _safe_get_text_from_dt(getattr(p, "DacTrung", None))
        if not dt_text:
            scored.append((0.0, p))
            continue

        score = 0.0

        # ⭐ 1. ƯU TIÊN MATCH CẶP (LOẠI + MÀU) — quan trọng nhất!
        for pat in pairs:
            if re.search(pat, dt_text):
                score += 5.0

        # ⭐ 2. Match loại trang phục (nhưng KHÔNG nâng cao điểm)
        for w in clothes:
            if w in dt_text:
                score += 1.0

        # ⭐ 3. Match màu → nhưng nếu KHÔNG có loại thì giảm sức ảnh hưởng
        for c in colors:
            if c in dt_text:
                score += 0.5

        scored.append((score, p))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [p for s, p in scored]

import logging
logger = logging.getLogger("uvicorn")

@router.get("/get/feature/{detect_person_feature}", response_model=List[NhanDangNguoiSearchOut])
def get_person_by_feature_ai(
    detect_person_feature: str,
    db: Session = Depends(get_db),
    limit: int = Query(10, ge=1, le=50, description="Số lượng kết quả tối đa (top-K)")
):
    """
    Tìm kiếm người theo mô tả tiếng Việt bằng vector index (.npz):
      1. Encode câu query -> vector (mSigLIP).
      2. Tính cosine similarity với index đã build.
      3. Lấy top-K IdNhanDangNguoi và trả về đúng thứ tự.
    KHÔNG dùng json_extract() để tránh lỗi JSON bẩn trong DB.
    """
    query = (detect_person_feature or "").strip()
    if not query:
        raise HTTPException(status_code=400, detail="Mô tả không được để trống.")

    # 1) Lấy model & encode query (vẫn như cũ)
    model = get_model()
    try:
        with torch.no_grad():
            q_vec = encode_text(model, query)  # (1, D), đã normalize
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi encode truy vấn: {e}")

    # 2) Dùng FAISS index để search
    try:
        faiss_results = search_by_text_indexed(model, query, top_k=limit)
    # faiss_results = List[(IdNhanDangNguoi, score)]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi FAISS search: {e}")

    if not faiss_results:
        raise HTTPException(status_code=404, detail="Index rỗng hoặc không có kết quả.")

    # 🔍 DEBUG: log toàn bộ kết quả trả về từ FAISS
    for rank, (pid, score) in enumerate(faiss_results, start=1):
        logger.info(f"[FAISS RESULT] rank={rank}, id={pid}, score={score:.4f}, query='{query}'")

    top_ids = [pid for (pid, sc) in faiss_results]


    # 4) Lấy dữ liệu DB theo đúng thứ tự top_ids
    from sqlalchemy.orm import selectinload

    persons = (
        db.query(models.NhanDangNguoi)
          .options(
              selectinload(models.NhanDangNguoi.anh)
              .selectinload(models.Anh.camera)
          )
          .filter(models.NhanDangNguoi.IdNhanDangNguoi.in_(top_ids))
          .all()
    )
    logger.info(f"[DB FETCH] persons loaded = {len(persons)}")
    if persons:
       p0 = persons[0]
       logger.info(
           f"[DB SAMPLE] Id={p0.IdNhanDangNguoi} "
      	   f"Anh={getattr(p0.anh, 'IdAnh', None)} "
       	   f"AnhThoiGian={getattr(p0.anh, 'ThoiGian', None)} "
       	   f"AnhCamIp={getattr(getattr(p0.anh, 'camera', None), 'IpCamera', None)}"
        )

    by_id = {p.IdNhanDangNguoi: p for p in persons}
    ordered_persons = [by_id.get(int(i)) for i in top_ids if int(i) in by_id]
    ordered_persons = [p for p in ordered_persons if p is not None]

    if not ordered_persons:
        raise HTTPException(status_code=404, detail="Không tìm thấy người phù hợp.")



    return ordered_persons

    # RERANK theo từ khóa màu + trang phục như bạn làm
   # ordered_persons = _rerank_by_keywords(query, ordered_persons)
@router.get("/get/caption/{keyword}", response_model=List[schemas.NhanDangNguoi])
def get_person_by_caption(keyword: str, db: Session = Depends(get_db)):
    """
    Tìm kiếm người theo từ khóa xuất hiện trong bất kỳ caption nào trong DacTrung.
    """
    keyword_lower = keyword.lower()
    persons = db.query(models.NhanDangNguoi).all()
    filtered = []
    for p in persons:
        dac_trung = p.DacTrung or {}
        captions = dac_trung.get("captions", [])
        # captions có thể là list hoặc chuỗi JSON, cần kiểm tra kiểu
        if isinstance(captions, str):
            try:
                captions = json.loads(captions)
            except Exception:
                captions = [captions]
        for cap in captions:
            if keyword_lower in cap.lower():
                filtered.append(p)
                break
    return filtered



@router.post("/post", response_model=schemas.NhanDangNguoi, status_code=status.HTTP_201_CREATED)
def create_person(person: schemas.NhanDangNguoiCreate, db: Session = Depends(get_db)):
    new_person = models.NhanDangNguoi(
        **person.dict()
    )
    db.add(new_person)
    db.commit()
    db.refresh(new_person)
    return new_person

# @router.put("/put/{person_id}", response_model=schemas.NhanDangNguoi)
# def update_person(person_id: int, update_data: schemas.NhanDangNguoiUpdate, db: Session = Depends(get_db)):
#     person = db.query(models.NhanDangNguoi).filter(models.NhanDangNguoi.IdNhanDangNguoi == person_id).first()
#     if not person:
#         raise HTTPException(status_code=404, detail="Không tìm thấy người")
    
#     for key, value in update_data.dict(exclude_unset=True).items():
#         setattr(person, key, value)

#     person.updated_at = datetime.now()
#     db.commit()
#     db.refresh(person)
#     return person

@router.put("/put/id/{id}")
def update_do_tin_cay(
    id: int = Path(...),
    body: schemas.UpdateDoTinCayRequest = None,
    db: Session = Depends(get_db)
):
    person = db.query(models.NhanDangNguoi).filter(models.NhanDangNguoi.IdNhanDangNguoi == id).first()
    if not person:
        raise HTTPException(status_code=404, detail="Không tìm thấy người")

    person.DoTinCay = body.DoTinCay
    person.updated_at = datetime.now()
    db.commit()
    db.refresh(person)

    return {"message": "Cập nhật độ tin cậy thành công", "DoTinCay": person.DoTinCay}

@router.put("/put/image/{image_id}", response_model=schemas.NhanDangNguoi)
def update_person_by_image(image_id: int, update_data: schemas.NhanDangNguoiUpdate, db: Session = Depends(get_db)):
    persons = db.query(models.NhanDangNguoi).filter(models.NhanDangNguoi.IdAnh == image_id).all()
    if not persons:
        raise HTTPException(status_code=404, detail="Không tìm thấy người với ảnh này")
    
    for person in persons:
        for key, value in update_data.dict(exclude_unset=True).items():
            setattr(person, key, value)
        person.updated_at = datetime.now()

    db.commit()
    return persons

@router.put("/put/location/{location}", response_model=List[schemas.NhanDangNguoi])
def update_person_by_location(location: str, update_data: schemas.NhanDangNguoiUpdate, db: Session = Depends(get_db)):
    persons = db.query(models.NhanDangNguoi).filter(models.NhanDangNguoi.ViTri.like(f"%{location}%")).all()
    if not persons:
        raise HTTPException(status_code=404, detail="Không tìm thấy người ở vị trí này")
    
    for person in persons:
        for key, value in update_data.dict(exclude_unset=True).items():
            setattr(person, key, value)
        person.updated_at = datetime.now()

    db.commit()
    return persons

@router.put("/put/camera/{camera_id}", response_model=List[schemas.NhanDangNguoi])
def update_person_by_camera(camera_id: int, update_data: schemas.NhanDangNguoiUpdate, db: Session = Depends(get_db)):
    persons = db.query(models.NhanDangNguoi).filter(models.NhanDangNguoi.IdCamera == camera_id).all()
    if not persons:
        raise HTTPException(status_code=404, detail="Không tìm thấy người với camera này")
    
    for person in persons:
        for key, value in update_data.dict(exclude_unset=True).items():
            setattr(person, key, value)
        person.updated_at = datetime.now()

    db.commit()
    return persons


@router.delete("/delete/id/{person_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_person(person_id: int, db: Session = Depends(get_db)):
    person = db.query(models.NhanDangNguoi).filter(models.NhanDangNguoi.IdNhanDangNguoi == person_id).first()
    if not person:
        raise HTTPException(status_code=404, detail="Không tìm thấy người")
    
    db.delete(person)
    db.commit()
    return None
