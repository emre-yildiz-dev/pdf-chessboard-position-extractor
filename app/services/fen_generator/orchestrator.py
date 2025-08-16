from pathlib import Path
from typing import List, Dict, Optional
import asyncio
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from loguru import logger
import time

from app.core.config import settings
from app.services.pdf_extractor import PDFParser, ImageExtractor, TextExtractor
from app.services.chess_recognition import BoardDetector, PieceClassifier, PositionMapper
from app.models.chess import ChessPosition, ExtractionResult
from app.schemas.pdf import ExtractionOptions


class FENExtractionOrchestrator:
    """Orchestrate the entire FEN extraction process"""
    
    def __init__(self):
        self.pdf_parser = None
        self.image_extractor = ImageExtractor()
        self.text_extractor = TextExtractor()
        self.board_detector = BoardDetector()
        self.piece_classifier = PieceClassifier()
        self.position_mapper = PositionMapper()
        self.executor = ThreadPoolExecutor(max_workers=4)
    
    async def extract_from_pdf(self, 
                              pdf_path: str, 
                              options: ExtractionOptions,
                              job_id: str) -> ExtractionResult:
        """Main extraction method"""
        start_time = time.time()
        positions = []
        errors = []
        
        try:
            with PDFParser(pdf_path) as parser:
                self.pdf_parser = parser
                total_pages = parser.get_page_count()
                
                # Determine pages to process
                pages_to_process = self._get_pages_to_process(total_pages, options)
                
                # Process each page
                for page_num in pages_to_process:
                    try:
                        page_positions = await self._process_page(page_num, options)
                        positions.extend(page_positions)
                    except Exception as e:
                        error_msg = f"Error processing page {page_num}: {str(e)}"
                        logger.error(error_msg)
                        errors.append(error_msg)
            
            # Deduplicate positions
            positions = self._deduplicate_positions(positions)
            
            # Sort by confidence
            positions.sort(key=lambda x: x.confidence, reverse=True)
            
            processing_time = time.time() - start_time
            
            return ExtractionResult(
                pdf_id=job_id,
                filename=Path(pdf_path).name,
                total_pages=total_pages,
                positions_found=positions,
                processing_time=processing_time,
                errors=errors,
                metadata={
                    'options': options.dict(),
                    'pages_processed': len(pages_to_process)
                }
            )
        
        except Exception as e:
            logger.error(f"Fatal error during extraction: {e}")
            return ExtractionResult(
                pdf_id=job_id,
                filename=Path(pdf_path).name,
                total_pages=0,
                positions_found=[],
                processing_time=time.time() - start_time,
                errors=[str(e)]
            )
    
    def _get_pages_to_process(self, total_pages: int, options: ExtractionOptions) -> List[int]:
        """Determine which pages to process"""
        if options.page_range:
            return [p for p in options.page_range if 0 <= p < total_pages]
        
        max_pages = min(options.max_pages or total_pages, total_pages)
        return list(range(max_pages))
    
    async def _process_page(self, page_num: int, options: ExtractionOptions) -> List[ChessPosition]:
        """Process a single PDF page"""
        positions = []
        
        # Process in parallel
        tasks = []
        
        if options.extract_text:
            tasks.append(self._extract_text_positions(page_num))
        
        if options.extract_images:
            tasks.append(self._extract_image_positions(page_num, options))
        
        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for result in results:
                if isinstance(result, Exception):
                    logger.error(f"Task failed: {result}")
                elif result:
                    positions.extend(result)
        
        return positions
    
    async def _extract_text_positions(self, page_num: int) -> List[ChessPosition]:
        """Extract positions from text"""
        loop = asyncio.get_event_loop()
        
        def extract():
            positions = []
            
            # Get page text
            text = self.pdf_parser.extract_page_text(page_num)
            
            # Extract chess notations
            text_positions = self.text_extractor.extract_all_positions(text)
            
            for pos in text_positions:
                if pos.get('fen'):
                    chess_pos = ChessPosition(
                        page_number=page_num,
                        position_type='text',
                        confidence=pos.get('confidence', 0.5),
                        fen=pos['fen'],
                        raw_text=pos.get('moves', [])
                    )
                    positions.append(chess_pos)
            
            return positions
        
        return await loop.run_in_executor(self.executor, extract)
    
    async def _extract_image_positions(self, page_num: int, options: ExtractionOptions) -> List[ChessPosition]:
        """Extract positions from images"""
        loop = asyncio.get_event_loop()
        
        def extract():
            positions = []
            
            # Extract images from page
            images = self.pdf_parser.extract_page_images(page_num)
            
            for img, metadata in images:
                # Check minimum size
                if img.width < settings.MIN_BOARD_SIZE or img.height < settings.MIN_BOARD_SIZE:
                    continue
                
                # Detect board
                board_result = self.board_detector.detect_board(img)
                
                if board_result and board_result['confidence'] >= options.min_confidence:
                    # Extract board region
                    board_img = self.board_detector.extract_board(img, board_result)
                    
                    # Classify pieces
                    board_state = self.piece_classifier.classify_board(board_img)
                    
                    # Validate board state
                    validation = self.piece_classifier.validate_board_state(board_state)
                    
                    if validation['valid'] or len(validation['issues']) <= 2:
                        # Convert to FEN
                        fen = self.position_mapper.board_state_to_fen(board_state)
                        
                        # Validate FEN
                        is_valid, error = self.position_mapper.validate_fen(fen)
                        
                        if is_valid:
                            chess_pos = ChessPosition(
                                page_number=page_num,
                                position_type='image',
                                confidence=board_result['confidence'],
                                fen=fen,
                                image_bbox=metadata.get('bbox')
                            )
                            positions.append(chess_pos)
            
            # Also try to detect board in full page render if no boards found
            if not positions and options.use_ocr:
                page_img = self.pdf_parser.render_page_as_image(page_num)
                if page_img:
                    positions.extend(self._process_page_image(page_img, page_num, options))
            
            return positions
        
        return await loop.run_in_executor(self.executor, extract)
    
    def _process_page_image(self, page_img: Image.Image, page_num: int, options: ExtractionOptions) -> List[ChessPosition]:
        """Process full page as image"""
        positions = []
        
        # Detect board in page
        board_result = self.board_detector.detect_board(page_img)
        
        if board_result and board_result['confidence'] >= options.min_confidence:
            # Extract board region
            board_img = self.board_detector.extract_board(page_img, board_result)
            
            # Classify pieces
            board_state = self.piece_classifier.classify_board(board_img)
            
            # Convert to FEN
            fen = self.position_mapper.board_state_to_fen(board_state)
            
            # Validate FEN
            is_valid, error = self.position_mapper.validate_fen(fen)
            
            if is_valid:
                chess_pos = ChessPosition(
                    page_number=page_num,
                    position_type='page_render',
                    confidence=board_result['confidence'] * 0.9,  # Slightly lower confidence
                    fen=fen,
                    image_bbox=board_result.get('bbox')
                )
                positions.append(chess_pos)
        
        return positions
    
    def _deduplicate_positions(self, positions: List[ChessPosition]) -> List[ChessPosition]:
        """Remove duplicate positions"""
        seen_fens = set()
        unique_positions = []
        
        for pos in positions:
            if pos.fen and pos.fen not in seen_fens:
                seen_fens.add(pos.fen)
                unique_positions.append(pos)
            elif not pos.fen:
                # Keep positions without FEN (might have board data)
                unique_positions.append(pos)
        
        return unique_positions
    
    def cleanup(self):
        """Cleanup resources"""
        if self.executor:
            self.executor.shutdown(wait=False)