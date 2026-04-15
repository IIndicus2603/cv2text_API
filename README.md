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
pip install -r requirements.txt

uvicorn main:app --reload
```

Server chạy tại `localhost:8000`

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
```
```
415: "Unsupported file type: '.jpg'. Supported: ['.docx', '.pdf']"
```

### File rỗng hoặc chỉ có ảnh
Extractor chạy bình thường nhưng không lấy được text thì trả về `422 Unprocessable Entity`.

```bash
curl -X POST localhost:8000/UploadCV -F "file=@empty.pdf"
```
```
422: "No text content extracted (file may be empty or image-only)"
```

### Thư mục không tồn tại
```bash
curl -X POST localhost:8000/UploadMultipleCVs \
  -F "folder_path=/path/khong/ton/tai"
```
```
400: "Folder not found"
```

### Thư mục không có file nào được hỗ trợ
Trả về `400` thay vì danh sách rỗng.

```bash
400: "No supported files found in the specified folder"
```

### File bị corrupt hoặc lỗi đọc
Exception được bắt trong `_process_single_file` / `_process_file`, ghi log lỗi và trả về `CVResult` với `status = ERROR`. Với upload đơn lẻ thì trả `422`, còn với upload thư mục thì vẫn tiếp tục xử lý các file còn lại.

---

Tất cả lỗi đều được ghi vào `app.log` để debug sau.

