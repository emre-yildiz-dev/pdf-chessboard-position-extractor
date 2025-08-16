from fastapi import APIRouter, HTTPException
from typing import List
import chess
import chess.svg
import base64
from io import BytesIO

from app.schemas.fen import (
    FENValidationRequest,
    FENValidationResponse,
    FENConversionRequest,
    FENConversionResponse
)
from app.services.chess_recognition import PositionMapper

router = APIRouter()
position_mapper = PositionMapper()


@router.post("/validate", response_model=FENValidationResponse)
async def validate_fen(request: FENValidationRequest):
    """Validate a FEN string and return position information"""
    
    try:
        board = chess.Board(request.fen)
        
        # Get ASCII representation
        board_viz = str(board)
        
        # Get legal moves
        legal_moves = [str(move) for move in board.legal_moves][:20]  # Limit to 20 moves
        
        return FENValidationResponse(
            valid=True,
            fen=request.fen,
            board_visualization=board_viz,
            legal_moves=legal_moves,
            is_check=board.is_check(),
            is_checkmate=board.is_checkmate(),
            is_stalemate=board.is_stalemate(),
            is_game_over=board.is_game_over()
        )
    
    except ValueError as e:
        return FENValidationResponse(
            valid=False,
            fen=request.fen,
            error=str(e)
        )


@router.post("/convert", response_model=FENConversionResponse)
async def convert_notation_to_fen(request: FENConversionRequest):
    """Convert PGN or algebraic notation to FEN"""
    
    try:
        if request.format == "pgn":
            # Parse PGN
            import chess.pgn
            from io import StringIO
            
            pgn_io = StringIO(request.notation)
            game = chess.pgn.read_game(pgn_io)
            
            if not game:
                raise ValueError("Invalid PGN format")
            
            # Get all positions
            board = game.board()
            positions = [board.fen()]
            
            for move in game.mainline_moves():
                board.push(move)
                positions.append(board.fen())
            
            return FENConversionResponse(
                fen=positions[-1] if positions else chess.Board().fen(),
                positions=positions,
                final_position=positions[-1] if positions else chess.Board().fen()
            )
        
        elif request.format == "algebraic":
            # Parse algebraic notation
            board = chess.Board()
            positions = [board.fen()]
            
            # Split moves
            moves = request.notation.replace("\n", " ").split()
            
            for move_text in moves:
                # Skip move numbers
                if move_text[0].isdigit():
                    continue
                
                try:
                    move = board.parse_san(move_text)
                    board.push(move)
                    positions.append(board.fen())
                except:
                    # Skip invalid moves
                    continue
            
            return FENConversionResponse(
                fen=board.fen(),
                positions=positions,
                final_position=board.fen()
            )
        
        else:
            raise HTTPException(status_code=400, detail="Invalid format. Use 'pgn' or 'algebraic'")
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/analyze/{fen}")
async def analyze_position(fen: str):
    """Analyze a chess position"""
    
    try:
        # Replace URL encoding
        fen = fen.replace("_", "/")
        
        # Validate FEN
        board = chess.Board(fen)
        
        # Get evaluation
        evaluation = position_mapper.get_position_evaluation(fen)
        
        # Get piece placement
        pieces = {}
        for square in chess.SQUARES:
            piece = board.piece_at(square)
            if piece:
                square_name = chess.square_name(square)
                pieces[square_name] = {
                    "type": piece.symbol().lower(),
                    "color": "white" if piece.color else "black"
                }
        
        return {
            "fen": fen,
            "valid": True,
            "pieces": pieces,
            "evaluation": evaluation,
            "turn": "white" if board.turn else "black",
            "castling_rights": board.castling_xfen(),
            "en_passant": chess.square_name(board.ep_square) if board.ep_square else None,
            "halfmove_clock": board.halfmove_clock,
            "fullmove_number": board.fullmove_number
        }
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid FEN: {str(e)}")


@router.get("/svg/{fen}")
async def get_position_svg(fen: str, size: int = 400):
    """Get SVG representation of a chess position"""
    
    try:
        # Replace URL encoding
        fen = fen.replace("_", "/")
        
        # Validate FEN
        board = chess.Board(fen)
        
        # Generate SVG
        svg = chess.svg.board(board, size=size)
        
        return {
            "fen": fen,
            "svg": svg
        }
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid FEN: {str(e)}")


@router.post("/make-move")
async def make_move(fen: str, move: str):
    """Make a move on a position and return new FEN"""
    
    try:
        board = chess.Board(fen)
        
        # Parse and validate move
        try:
            chess_move = board.parse_san(move)
        except:
            chess_move = board.parse_uci(move)
        
        if chess_move not in board.legal_moves:
            raise ValueError(f"Illegal move: {move}")
        
        # Make move
        board.push(chess_move)
        
        return {
            "original_fen": fen,
            "move": str(chess_move),
            "new_fen": board.fen(),
            "is_check": board.is_check(),
            "is_checkmate": board.is_checkmate(),
            "is_stalemate": board.is_stalemate(),
            "is_game_over": board.is_game_over()
        }
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/starting-position")
async def get_starting_position():
    """Get the standard chess starting position"""
    
    board = chess.Board()
    
    return {
        "fen": board.fen(),
        "description": "Standard chess starting position"
    }


@router.post("/from-pieces")
async def create_position_from_pieces(pieces: List[dict]):
    """Create a FEN from a list of pieces and their positions"""
    
    try:
        board = chess.Board()
        board.clear()
        
        for piece_data in pieces:
            square = chess.parse_square(piece_data["position"])
            piece_type = piece_data["type"].lower()
            color = piece_data["color"].lower()
            
            if color == "white":
                piece_symbol = piece_type.upper()
            else:
                piece_symbol = piece_type.lower()
            
            piece = chess.Piece.from_symbol(piece_symbol)
            board.set_piece_at(square, piece)
        
        # Set default values for other FEN components
        fen = board.board_fen() + " w KQkq - 0 1"
        
        # Validate the created FEN
        test_board = chess.Board(fen)
        
        return {
            "fen": fen,
            "valid": True,
            "piece_count": len(pieces)
        }
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))