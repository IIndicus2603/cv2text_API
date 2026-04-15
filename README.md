# CV Extractor Service

Một API đơn giản để upload và trích xuất văn bản từ file CV (PDF, DOCX). Dùng FastAPI ở backend, pdfplumber để đọc PDF, python-docx để đọc DOCX.

---

## Cấu trúc project

```
├── main.py          # FastAPI app, định nghĩa các endpoint
├── extractor.py     # Logic trích xuất văn bản từ file
├── models.py        # Pydantic models (CVResult, CVStatus)
└── static/
    └── index.html   # Frontend đơn giản
```

---

## Cài đặt & chạy

```bash
pip install fastapi uvicorn pdfplumber python-docx

uvicorn main:app --reload
```

Server chạy tại `http://localhost:8000`

---

## Các endpoint

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/` | Frontend |
| GET | `/Storage` | Xem toàn bộ CV đã upload |
| GET | `/Search?cv=<tên>` | Tìm CV theo tên file |
| POST | `/UploadCV` | Upload 1 file CV |
| POST | `/UploadMultipleCVs` | Upload cả thư mục |

---

## Test bằng curl

**Upload 1 file:**
```bash
curl -X POST localhost:8000/UploadCV \
  -F "file=@/path/to/cv.pdf"
```

**Upload cả thư mục:**
```bash
curl -X POST localhost:8000/UploadMultipleCVs \
  -F "folder_path=/path/to/cv_folder"
```

**Xem tất cả CV đã lưu:**
```bash
curl localhost:8000/Storage
```

**Tìm CV theo tên (không cần đuôi file):**
```bash
curl "localhost:8000/Search?cv=CV1"
```

---

## Xử lý edge case

### File sai định dạng (vd: `.txt`, `.jpg`)
API trả về `415 Unsupported Media Type` ngay lập tức mà không xử lý gì thêm.

```bash
curl -X POST localhost:8000/UploadCV -F "file=@photo.jpg"
# → 415: "Unsupported file type: '.jpg'. Supported: ['.docx', '.pdf']"
```

### File rỗng hoặc chỉ có ảnh (PDF scan không có text layer)
Extractor chạy bình thường nhưng không lấy được text → trả về `422 Unprocessable Entity`.

```bash
curl -X POST http://localhost:8000/UploadCV -F "file=@empty.pdf"
# → 422: "No text content extracted (file may be empty or image-only)"
```

> **Lưu ý:** PDF dạng scan (ảnh chụp) sẽ bị lỗi này vì pdfplumber không có OCR. Cần tích hợp thêm Tesseract nếu muốn hỗ trợ loại này.

### Thư mục không tồn tại
```bash
curl -X POST http://localhost:8000/UploadMultipleCVs \
  -F "folder_path=/path/khong/ton/tai"
# → 400: "Folder not found: '/path/khong/ton/tai'"
```

### Thư mục không có file nào được hỗ trợ
Trả về `400` thay vì danh sách rỗng.

```bash
# → 400: "No supported files found in the specified folder"
```

### File bị corrupt hoặc lỗi đọc
Exception được bắt trong `_process_single_file` / `_process_file`, ghi log lỗi và trả về `CVResult` với `status = ERROR`. Với upload đơn lẻ thì trả `422`, còn với upload thư mục thì vẫn tiếp tục xử lý các file còn lại (không dừng cả batch).

---

## Error handling — tóm tắt

| Tình huống | HTTP Code | Xử lý ở đâu |
|---|---|---|
| Sai đuôi file | 415 | `main.py` — kiểm tra trước khi extract |
| File rỗng / không có text | 422 | `extractor.py` → `main.py` |
| Thư mục không tồn tại | 400 | `main.py` |
| Thư mục không có file hợp lệ | 400 | `main.py` |
| File lỗi / corrupt | 422 (đơn lẻ) / bỏ qua (batch) | `extractor.py` try-catch |
| CV không tìm thấy trong storage | 404 | `main.py` |

Tất cả lỗi đều được ghi vào `app.log` để debug sau.

---

## Một vài điều cần lưu ý

- Storage (`cv_storage`) là **in-memory**, tức là restart server là mất hết. Nếu cần persistent thì phải gắn thêm database.
- Tên file được lưu theo dạng **lowercase không có đuôi** (vd: `nguyen_van_a`), tìm kiếm cũng theo format này.
- Upload thư mục xử lý **async đồng thời** nên khá nhanh với số lượng lớn file.
- File PDF dạng scan (ảnh) **không được hỗ trợ** — cần OCR để xử lý loại này.