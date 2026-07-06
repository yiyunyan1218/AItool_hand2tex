from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.compile import router as compile_router
from backend.api.convert import router as convert_router
from backend.api.export import router as export_router
from backend.api.jobs import router as jobs_router
from backend.api.latex import router as latex_router
from backend.api.pages import router as pages_router
from backend.api.recognize import router as recognize_router
from backend.api.repair import router as repair_router
from backend.api.upload import router as upload_router


app = FastAPI(
    title="HandNote2TeX API",
    version="0.1.0",
    description="Backend API for the HandNote2TeX MVP.",
)

app.include_router(upload_router)
app.include_router(jobs_router)
app.include_router(pages_router)
app.include_router(recognize_router)
app.include_router(latex_router)
app.include_router(compile_router)
app.include_router(repair_router)
app.include_router(export_router)
app.include_router(convert_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "handnote2tex-backend"}


@app.get("/api/health")
def api_health_check() -> dict[str, str]:
    return {"status": "ok", "service": "handnote2tex-backend"}
