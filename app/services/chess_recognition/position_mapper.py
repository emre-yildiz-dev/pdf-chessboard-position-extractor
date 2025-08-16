from typing import List, Dict, Optional, Tuple
import chess
from loguru import logger

from app.models.chess import ChessBoard, ChessPiece, PieceType, Color


class PositionMapper:
    """Map detected pieces to chess positions and generate FEN"""
    
    def __init__(self):
        self.files = 'abcdefgh'
        self.ranks = '87654321'  # Top to bottom in image
    
    def board_state_to_fen(self, board_state: List[List[Optional[Dict]]]) -> str:
        """Convert board state from classifier to FEN string"""
        fen_rows = []
        
        for row_idx, row in enumerate(board_state):
            fen_row = ""
            empty_count = 0
            
            for col_idx, square in enumerate(row):
                if square is None or square['piece'] is None:
                    empty_count += 1
                else:
                    # Add empty squares count if any
                    if empty_count > 0:
                        fen_row += str(empty_count)
                        empty_count = 0
                    
                    # Add piece
                    piece_char = self._get_piece_char(square['piece'], square['color'])
                    fen_row += piece_char
            
            # Add remaining empty squares
            if empty_count > 0:
                fen_row += str(empty_count)
            
            fen_rows.append(fen_row)
        
        # Join rows with /
        position = '/'.join(fen_rows)
        
        # Add default FEN components (can be refined with additional detection)
        fen = f"{position} w KQkq - 0 1"
        
        return fen
    
    def _get_piece_char(self, piece_type: str, color: str) -> str:
        """Get FEN character for piece"""
        piece_map = {
            'pawn': 'p',
            'knight': 'n',
            'bishop': 'b',
            'rook': 'r',
            'queen': 'q',
            'king': 'k'
        }
        
        char = piece_map.get(piece_type.lower(), 'p')
        
        if color == 'white':
            return char.upper()
        else:
            return char
    
    def board_state_to_chess_board(self, board_state: List[List[Optional[Dict]]]) -> ChessBoard:
        """Convert board state to ChessBoard model"""
        pieces = []
        
        for row_idx, row in enumerate(board_state):
            for col_idx, square in enumerate(row):
                if square and square['piece']:
                    position = self.files[col_idx] + self.ranks[row_idx]
                    
                    piece = ChessPiece(
                        type=PieceType(square['piece'][0]) if square['piece'] != 'knight' else PieceType.KNIGHT,
                        color=Color(square['color']),
                        position=position
                    )
                    pieces.append(piece)
        
        return ChessBoard(pieces=pieces)
    
    def detect_castling_rights(self, board_state: List[List[Optional[Dict]]]) -> str:
        """Detect castling rights from board position"""
        castling = ""
        
        # Check white king on e1
        if self._check_piece_at(board_state, 7, 4, 'king', 'white'):
            # Check white rooks
            if self._check_piece_at(board_state, 7, 7, 'rook', 'white'):
                castling += 'K'
            if self._check_piece_at(board_state, 7, 0, 'rook', 'white'):
                castling += 'Q'
        
        # Check black king on e8
        if self._check_piece_at(board_state, 0, 4, 'king', 'black'):
            # Check black rooks
            if self._check_piece_at(board_state, 0, 7, 'rook', 'black'):
                castling += 'k'
            if self._check_piece_at(board_state, 0, 0, 'rook', 'black'):
                castling += 'q'
        
        return castling if castling else '-'
    
    def _check_piece_at(self, board_state: List[List[Optional[Dict]]], 
                       row: int, col: int, piece_type: str, color: str) -> bool:
        """Check if specific piece is at given position"""
        if 0 <= row < 8 and 0 <= col < 8:
            square = board_state[row][col]
            if square and square['piece'] == piece_type and square['color'] == color:
                return True
        return False
    
    def detect_en_passant(self, board_state: List[List[Optional[Dict]]], 
                         previous_state: Optional[List[List[Optional[Dict]]]]) -> Optional[str]:
        """Detect en passant square by comparing with previous position"""
        if not previous_state:
            return None
        
        # Look for pawn that moved two squares
        for col in range(8):
            # Check white pawn advance
            if (self._check_piece_at(board_state, 3, col, 'pawn', 'white') and
                self._check_piece_at(previous_state, 1, col, 'pawn', 'white') and
                not self._check_piece_at(previous_state, 3, col, 'pawn', 'white')):
                return self.files[col] + '3'
            
            # Check black pawn advance
            if (self._check_piece_at(board_state, 4, col, 'pawn', 'black') and
                self._check_piece_at(previous_state, 6, col, 'pawn', 'black') and
                not self._check_piece_at(previous_state, 4, col, 'pawn', 'black')):
                return self.files[col] + '6'
        
        return None
    
    def validate_fen(self, fen: str) -> Tuple[bool, Optional[str]]:
        """Validate FEN string"""
        try:
            board = chess.Board(fen)
            return True, None
        except ValueError as e:
            return False, str(e)
    
    def refine_fen(self, fen: str, metadata: Dict) -> str:
        """Refine FEN with additional metadata"""
        try:
            board = chess.Board(fen)
            
            # Update castling rights if provided
            if 'castling_rights' in metadata:
                board.set_castling_fen(metadata['castling_rights'])
            
            # Update en passant if provided
            if 'en_passant' in metadata and metadata['en_passant']:
                board.ep_square = chess.parse_square(metadata['en_passant'])
            
            # Update turn if provided
            if 'turn' in metadata:
                board.turn = chess.WHITE if metadata['turn'] == 'white' else chess.BLACK
            
            # Update move counters if provided
            if 'halfmove_clock' in metadata:
                board.halfmove_clock = metadata['halfmove_clock']
            if 'fullmove_number' in metadata:
                board.fullmove_number = metadata['fullmove_number']
            
            return board.fen()
        
        except Exception as e:
            logger.warning(f"Failed to refine FEN: {e}")
            return fen
    
    def get_legal_moves(self, fen: str) -> List[str]:
        """Get legal moves for position"""
        try:
            board = chess.Board(fen)
            return [str(move) for move in board.legal_moves]
        except:
            return []
    
    def get_position_evaluation(self, fen: str) -> Dict:
        """Basic position evaluation"""
        try:
            board = chess.Board(fen)
            
            # Count material
            material = {
                'white': 0,
                'black': 0
            }
            
            piece_values = {
                chess.PAWN: 1,
                chess.KNIGHT: 3,
                chess.BISHOP: 3,
                chess.ROOK: 5,
                chess.QUEEN: 9
            }
            
            for square in chess.SQUARES:
                piece = board.piece_at(square)
                if piece:
                    value = piece_values.get(piece.piece_type, 0)
                    if piece.color == chess.WHITE:
                        material['white'] += value
                    else:
                        material['black'] += value
            
            return {
                'material': material,
                'is_check': board.is_check(),
                'is_checkmate': board.is_checkmate(),
                'is_stalemate': board.is_stalemate(),
                'is_insufficient_material': board.is_insufficient_material(),
                'is_game_over': board.is_game_over(),
                'turn': 'white' if board.turn == chess.WHITE else 'black',
                'legal_moves_count': board.legal_moves.count()
            }
        
        except Exception as e:
            logger.error(f"Failed to evaluate position: {e}")
            return {}