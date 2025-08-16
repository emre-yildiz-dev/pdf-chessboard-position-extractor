from typing import Optional, List, Dict
from pydantic import BaseModel, Field, validator
import chess


class FENValidationRequest(BaseModel):
    fen: str
    
    @validator("fen")
    def validate_fen_format(cls, v):
        try:
            chess.Board(v)
        except ValueError as e:
            raise ValueError(f"Invalid FEN: {str(e)}")
        return v


class FENValidationResponse(BaseModel):
    valid: bool
    fen: str
    error: Optional[str] = None
    board_visualization: Optional[str] = None  # ASCII representation
    legal_moves: List[str] = []
    is_check: bool = False
    is_checkmate: bool = False
    is_stalemate: bool = False
    is_game_over: bool = False
    
    
class FENConversionRequest(BaseModel):
    notation: str  # PGN or algebraic notation
    format: str = "pgn"  # "pgn" or "algebraic"


class FENConversionResponse(BaseModel):
    fen: str
    positions: List[str]  # List of FENs for each move
    final_position: str


class ChessPositionResponse(BaseModel):
    fen: str
    confidence: float = Field(ge=0.0, le=1.0)
    page_number: int
    position_type: str  # "image", "text", "diagram"
    bbox: Optional[List[float]] = None  # [x1, y1, x2, y2]
    metadata: Dict = {}