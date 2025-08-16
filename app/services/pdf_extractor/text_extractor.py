import re
from typing import List, Dict, Optional, Tuple
from loguru import logger
import chess
import chess.pgn
from io import StringIO


class TextExtractor:
    """Extract chess positions from text content"""
    
    def __init__(self):
        # Regex patterns for chess notation
        self.fen_pattern = re.compile(
            r'([rnbqkpRNBQKP1-8]+\/[rnbqkpRNBQKP1-8]+\/[rnbqkpRNBQKP1-8]+\/'
            r'[rnbqkpRNBQKP1-8]+\/[rnbqkpRNBQKP1-8]+\/[rnbqkpRNBQKP1-8]+\/'
            r'[rnbqkpRNBQKP1-8]+\/[rnbqkpRNBQKP1-8]+)\s+'
            r'([wb])\s+([KQkq-]+)\s+([a-h][36]|-)\s+(\d+)\s+(\d+)'
        )
        
        # Standard algebraic notation
        self.san_move_pattern = re.compile(
            r'\b(?:' 
            r'[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?[+#]?|'
            r'O-O-O|O-O|0-0-0|0-0'
            r')\b'
        )
        
        # Move number pattern
        self.move_number_pattern = re.compile(r'\b(\d+)\.\s*')
        
        # PGN header pattern
        self.pgn_header_pattern = re.compile(r'\[(\w+)\s+"([^"]+)"\]')
    
    def extract_fen_positions(self, text: str) -> List[Dict]:
        """Extract FEN positions from text"""
        positions = []
        
        for match in self.fen_pattern.finditer(text):
            fen = ' '.join(match.groups())
            
            # Validate FEN
            try:
                board = chess.Board(fen)
                positions.append({
                    'fen': fen,
                    'type': 'fen',
                    'valid': True,
                    'confidence': 1.0,
                    'text_position': match.span()
                })
            except ValueError as e:
                logger.warning(f"Invalid FEN found: {fen}, error: {e}")
                positions.append({
                    'fen': fen,
                    'type': 'fen',
                    'valid': False,
                    'confidence': 0.5,
                    'error': str(e),
                    'text_position': match.span()
                })
        
        return positions
    
    def extract_pgn_games(self, text: str) -> List[Dict]:
        """Extract PGN games from text"""
        games = []
        
        # Look for PGN-like structures
        pgn_blocks = self._find_pgn_blocks(text)
        
        for block in pgn_blocks:
            try:
                # Parse PGN
                pgn_io = StringIO(block)
                game = chess.pgn.read_game(pgn_io)
                
                if game:
                    # Extract all positions
                    board = game.board()
                    positions = [board.fen()]
                    
                    for move in game.mainline_moves():
                        board.push(move)
                        positions.append(board.fen())
                    
                    games.append({
                        'type': 'pgn',
                        'headers': dict(game.headers),
                        'moves': [str(move) for move in game.mainline_moves()],
                        'positions': positions,
                        'final_fen': positions[-1] if positions else None,
                        'confidence': 0.9
                    })
            except Exception as e:
                logger.warning(f"Failed to parse PGN block: {e}")
        
        return games
    
    def extract_algebraic_notation(self, text: str) -> List[Dict]:
        """Extract sequences of algebraic notation"""
        sequences = []
        
        # Find move sequences
        lines = text.split('\n')
        
        for line in lines:
            moves = self.san_move_pattern.findall(line)
            
            # Check if we have a meaningful sequence
            if len(moves) >= 4:  # At least 2 full moves
                sequence = self._parse_move_sequence(moves)
                if sequence:
                    sequences.append(sequence)
        
        return sequences
    
    def _find_pgn_blocks(self, text: str) -> List[str]:
        """Find potential PGN game blocks in text"""
        blocks = []
        
        # Split by double newlines
        sections = text.split('\n\n')
        
        for i, section in enumerate(sections):
            # Check if section contains PGN headers or moves
            has_headers = bool(self.pgn_header_pattern.search(section))
            has_moves = len(self.san_move_pattern.findall(section)) > 4
            
            if has_headers or has_moves:
                # Try to combine with next section if it looks like continuation
                pgn_text = section
                
                # Look ahead for move continuation
                if i + 1 < len(sections):
                    next_section = sections[i + 1]
                    if self.san_move_pattern.search(next_section):
                        pgn_text += '\n\n' + next_section
                
                blocks.append(pgn_text)
        
        return blocks
    
    def _parse_move_sequence(self, moves: List[str]) -> Optional[Dict]:
        """Parse a sequence of moves into positions"""
        try:
            board = chess.Board()
            positions = [board.fen()]
            valid_moves = []
            
            for move_text in moves:
                try:
                    # Clean move text
                    move_text = move_text.replace('0-0-0', 'O-O-O').replace('0-0', 'O-O')
                    
                    # Try to parse move
                    move = board.parse_san(move_text)
                    board.push(move)
                    positions.append(board.fen())
                    valid_moves.append(move_text)
                except:
                    # Skip invalid moves
                    continue
            
            if len(valid_moves) >= 2:
                return {
                    'type': 'algebraic',
                    'moves': valid_moves,
                    'positions': positions,
                    'final_fen': positions[-1],
                    'confidence': 0.7
                }
        except Exception as e:
            logger.warning(f"Failed to parse move sequence: {e}")
        
        return None
    
    def extract_chess_diagrams(self, text: str) -> List[Dict]:
        """Extract ASCII chess diagrams from text"""
        diagrams = []
        
        # Pattern for ASCII board representation
        board_pattern = re.compile(
            r'[╔═╗\+\-\|]*\n?'
            r'(?:[║\|]?[\.prnbqkPRNBQK\s]{15,}[║\|]?\n){8}'
            r'[╚═╝\+\-\|]*'
        )
        
        for match in board_pattern.finditer(text):
            diagram_text = match.group()
            board_state = self._parse_ascii_diagram(diagram_text)
            
            if board_state:
                diagrams.append({
                    'type': 'ascii_diagram',
                    'text': diagram_text,
                    'fen': board_state,
                    'confidence': 0.6,
                    'text_position': match.span()
                })
        
        return diagrams
    
    def _parse_ascii_diagram(self, diagram: str) -> Optional[str]:
        """Parse ASCII diagram into FEN"""
        try:
            lines = diagram.strip().split('\n')
            
            # Filter to board lines only
            board_lines = []
            for line in lines:
                # Remove borders and clean
                cleaned = re.sub(r'[║╔╗╚╝═\|\+\-]', '', line).strip()
                if cleaned and any(c in cleaned for c in 'prnbqkPRNBQK.'):
                    board_lines.append(cleaned)
            
            if len(board_lines) != 8:
                return None
            
            # Convert to FEN
            fen_rows = []
            for line in board_lines:
                # Replace spaces and dots with numbers
                row = ''
                empty_count = 0
                
                for char in line:
                    if char in ' .':
                        empty_count += 1
                    else:
                        if empty_count > 0:
                            row += str(empty_count)
                            empty_count = 0
                        if char in 'prnbqkPRNBQK':
                            row += char
                
                if empty_count > 0:
                    row += str(empty_count)
                
                fen_rows.append(row)
            
            # Basic FEN (position only, default other values)
            fen = '/'.join(fen_rows) + ' w KQkq - 0 1'
            
            # Validate
            chess.Board(fen)
            return fen
            
        except Exception as e:
            logger.debug(f"Failed to parse ASCII diagram: {e}")
            return None
    
    def extract_all_positions(self, text: str) -> List[Dict]:
        """Extract all types of chess positions from text"""
        all_positions = []
        
        # Extract FEN positions
        all_positions.extend(self.extract_fen_positions(text))
        
        # Extract PGN games
        pgn_games = self.extract_pgn_games(text)
        for game in pgn_games:
            if game.get('final_fen'):
                all_positions.append({
                    'fen': game['final_fen'],
                    'type': 'pgn_final',
                    'moves': game.get('moves', []),
                    'confidence': game.get('confidence', 0.9)
                })
        
        # Extract algebraic notation sequences
        sequences = self.extract_algebraic_notation(text)
        for seq in sequences:
            if seq.get('final_fen'):
                all_positions.append({
                    'fen': seq['final_fen'],
                    'type': 'algebraic_final',
                    'moves': seq.get('moves', []),
                    'confidence': seq.get('confidence', 0.7)
                })
        
        # Extract ASCII diagrams
        all_positions.extend(self.extract_chess_diagrams(text))
        
        return all_positions