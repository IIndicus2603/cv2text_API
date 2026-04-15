from fastapi import FastAPI, File,Form,UploadFile, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os
import logging

from extractor import EXTRACTOR_MAP, CVExtractorService
from models import CVStatus


_NOISY_LIBS = ("pdfminer", "pdfplumber", "docx")

# Cấu hình logging
def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler("app.log"),
            logging.StreamHandler()
        ]
    )

    for lib in _NOISY_LIBS:
        logging.getLogger(lib).setLevel(logging.WARNING)
setup_logging()

logger = logging.getLogger(__name__)

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

# Lưu kết quả trích xuất trong Storage tạm thời
cv_storage = {}

# frontend
@app.get("/")
def index():
    return FileResponse("static/index.html")


# Trả về tất cả CV đã trích xuất đang lưu trong Storage tạm thời
@app.get("/Storage")
def get_storage():
    return {"cv_storage": cv_storage}


# Tìm kiếm CV theo tên file
@app.get("/Search")
def search_CV(cv: str):
    result = cv_storage.get(cv.lower())
    if result is None:
        logger.warning("File not found in storage: '%s'", cv)
        raise HTTPException(status_code=404, detail=f"'{cv}' not found")
    return {"Search_results": result}


# Upload một file CV
@app.post("/UploadCV")
def upload_CV(file: UploadFile = File(...)):
    # Kiểm tra phần mở rộng của file và xem có supported không
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in EXTRACTOR_MAP:
        logger.warning("Unsupported file type uploaded: '%s' (ext: %s)", file.filename, ext)
        raise HTTPException(status_code=415, detail=f"Unsupported file type: '{ext}'. Supported: {sorted(EXTRACTOR_MAP)}")

    # Trích xuất văn bản từ file CV đã upload
    result = CVExtractorService()._process_single_file(file, ext)

    if result.status == CVStatus.ERROR:
        raise HTTPException(status_code=422, detail=result.error_message)

    cv_storage[os.path.splitext(file.filename)[0].lower()] = result
    return {"message": "CV uploaded successfully", "results": result}


# Upload thư mục chứa nhiều file CV
@app.post("/UploadMultipleCVs")
async def upload_multiple_CVs(folder_path: str = Form(...)):
    # Kiểm tra xem thư mục có tồn tại không
    if not os.path.isdir(folder_path):
        logger.warning("Folder not found: '%s'", folder_path)
        raise HTTPException(status_code=400, detail=f"Folder not found: '{folder_path}'")

    # Trích xuất văn bản từ tất cả file CV trong thư mục
    results = await CVExtractorService().extract_all(folder_path)

    if not results:
        raise HTTPException(status_code=400, detail="No supported files found in the specified folder")

    for result in results:
        cv_storage[os.path.splitext(result.file_name)[0].lower()] = result

    return {"message": "CV upload process completed", "results": results}
