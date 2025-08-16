from fastapi import APIRouter

from app.api.v1.endpoints import pdf, fen

api_router = APIRouter()

api_router.include_router(pdf.router, prefix="/pdf", tags=["PDF Processing"])
api_router.include_router(fen.router, prefix="/fen", tags=["FEN Operations"])