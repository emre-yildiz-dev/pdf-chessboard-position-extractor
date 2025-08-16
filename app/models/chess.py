from enum import Enum
from typing import Optional, List, Dict, Tuple
from pydantic import BaseModel, Field, validator
import chess


class PieceType(str, Enum):
    PAWN = "p"
    KNIGHT = "n"
    BISHOP = "b"
    ROOK = "r"
    QUEEN = "q"
    KING = "k"


class Color(str, Enum):
    WHITE = "white"
    BLACK = "black"


class ChessPiece(BaseModel):
    type: PieceType
    color: Color
    position: str  # Algebraic notation (e.g., "e4")
    
    @validator("position")
    def validate_position(cls, v):
        if len(v) != 2:
            raise ValueError("Position must be 2 characters")
        if v[0] not in "abcdefgh" or v[1] not in "12345678":
            raise ValueError("Invalid position format")
        return v


class ChessBoard(BaseModel):
    pieces: List[ChessPiece]
    turn: Color = Color.WHITE
    castling_rights: str = "KQkq"
    en_passant: Optional[str] = None
    halfmove_clock: int = 0
    fullmove_number: int = 1
    
    def to_fen(self) -> str:
        """Convert board state to FEN notation"""
        board = chess.Board()
        board.clear()
        
        for piece in self.pieces:
            square = chess.parse_square(piece.position)
            piece_symbol = piece.type.value
            if piece.color == Color.WHITE:
                piece_symbol = piece_symbol.upper()
            
            piece_obj = chess.Piece.from_symbol(piece_symbol)
            board.set_piece_at(square, piece_obj)
        
        # Set additional FEN components
        board.turn = chess.WHITE if self.turn == Color.WHITE else chess.BLACK
        board.castling_rights = chess.SquareSet()
        
        # Parse castling rights
        if 'K' in self.castling_rights:
            board.castling_rights |= chess.BB_H1
        if 'Q' in self.castling_rights:
            board.castling_rights |= chess.BB_A1
        if 'k' in self.castling_rights:
            board.castling_rights |= chess.BB_H8
        if 'q' in self.castling_rights:
            board.castling_rights |= chess.BB_A8
        
        # Set en passant
        if self.en_passant:
            board.ep_square = chess.parse_square(self.en_passant)
        
        board.halfmove_clock = self.halfmove_clock
        board.fullmove_number = self.fullmove_number
        
        return board.fen()
    
    @classmethod
    def from_fen(cls, fen: str) -> "ChessBoard":
        """Create board from FEN notation"""
        board = chess.Board(fen)
        pieces = []
        
        for square in chess.SQUARES:
            piece = board.piece_at(square)
            if piece:
                color = Color.WHITE if piece.color else Color.BLACK
                piece_type = PieceType(piece.symbol().lower())
                position = chess.square_name(square)
                pieces.append(ChessPiece(
                    type=piece_type,
                    color=color,
                    position=position
                ))
        
        return cls(
            pieces=pieces,
            turn=Color.WHITE if board.turn else Color.BLACK,
            castling_rights=board.castling_xfen(),
            en_passant=chess.square_name(board.ep_square) if board.ep_square else None,
            halfmove_clock=board.halfmove_clock,
            fullmove_number=board.fullmove_number
        )


class ChessPosition(BaseModel):
    """Represents a chess position found in a PDF"""
    page_number: int
    position_type: str  # "image", "text", "diagram"
    confidence: float = Field(ge=0.0, le=1.0)
    board: Optional[ChessBoard] = None
    fen: Optional[str] = None
    raw_text: Optional[str] = None
    image_bbox: Optional[Tuple[float, float, float, float]] = None  # x1, y1, x2, y2
    
    @validator("fen")
    def validate_fen(cls, v):
        if v:
            try:
                chess.Board(v)
            except ValueError:
                raise ValueError("Invalid FEN string")
        return v


class ExtractionResult(BaseModel):
    """Result of PDF chess position extraction"""
    pdf_id: str
    filename: str
    total_pages: int
    positions_found: List[ChessPosition]
    processing_time: float
    errors: List[str] = []
    metadata: Dict = {}