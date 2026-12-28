from fastapi import File, UploadFile, HTTPException, APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
from app.api.deps import get_db, get_current_user
from app.models.user import User
from app.schemas.resume import ResumeResponse, ResumeCreate, ApplySuggestionRequest
from app.services.resume_service import ResumeService

router = APIRouter(prefix="/resume", tags=["Resume & ATS"])

@router.get("", response_model=List[ResumeResponse])
async def list_resumes(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = ResumeService(db)
    return await service.list_resumes(current_user.id)

@router.post("", response_model=ResumeResponse, status_code=status.HTTP_201_CREATED)
async def create_resume(
    data: ResumeCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = ResumeService(db)
    return await service.create_resume(current_user.id, data)

@router.get("/{resume_id}", response_model=ResumeResponse)
async def get_resume(
    resume_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = ResumeService(db)
    return await service.get_resume(current_user.id, resume_id)

@router.post("/{resume_id}/suggestions/{sugg_id}/apply", response_model=ResumeResponse)
async def apply_suggestion(
    resume_id: UUID,
    sugg_id: UUID,
    data: ApplySuggestionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = ResumeService(db)
    return await service.apply_suggestion(current_user.id, resume_id, sugg_id)

@router.post("/parse")
def parse_document(file: UploadFile = File(...), user: User = Depends(get_current_user)):
    from io import BytesIO
    from zipfile import ZipFile
    from defusedxml.ElementTree import fromstring
    from pypdf import PdfReader

    data = file.file.read(3_000_001)
    if len(data) > 3_000_000:
        raise HTTPException(413, "Maximum file size is 3 MB")
    try:
        if data.startswith(b"%PDF-"):
            pdf = PdfReader(BytesIO(data), strict=True)
            if pdf.is_encrypted or len(pdf.pages) > 12:
                raise ValueError()
            text = "\n".join(page.extract_text() for page in pdf.pages)
        elif data.startswith(b"PK"):
            with ZipFile(BytesIO(data)) as doc:
                if sum(item.file_size for item in doc.infolist()) > 12_000_000:
                    raise ValueError()
                root = fromstring(doc.read("word/document.xml"))
                text = "\n".join("".join(t.text or "" for t in p.findall(".//{*}t"))
                                 for p in root.findall(".//{*}p"))
        else:
            raise ValueError()
        text = text.replace("\x00", "").strip()
        if not 0 < len(text) <= 60000:
            raise ValueError()
    except Exception:
        raise HTTPException(422, "Use a readable DOCX or text PDF up to 12 pages, or paste the text.")
    return {"text": text}
