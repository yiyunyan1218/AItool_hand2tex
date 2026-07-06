from pydantic import BaseModel


class PageAsset(BaseModel):
    page_id: str
    page_number: int
    original_path: str
    processed_path: str


class PageAssetResponse(BaseModel):
    page_id: str
    page_number: int
    original_url: str
    processed_url: str


class PageListResponse(BaseModel):
    job_id: str
    pages: list[PageAssetResponse]
