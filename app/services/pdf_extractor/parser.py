import fitz  # PyMuPDF
import io
from typing import List, Dict, Any, Optional, Tuple
from PIL import Image
import numpy as np
from loguru import logger
from pathlib import Path

from app.core.config import settings
from app.models.chess import ChessPosition


class PDFParser:
    """Main PDF parsing orchestrator"""
    
    def __init__(self, pdf_path: str):
        self.pdf_path = Path(pdf_path)
        self.doc = None
        self.metadata = {}
        
    def __enter__(self):
        self.doc = fitz.open(self.pdf_path)
        self._extract_metadata()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.doc:
            self.doc.close()
    
    def _extract_metadata(self):
        """Extract PDF metadata"""
        if self.doc:
            self.metadata = {
                "page_count": self.doc.page_count,
                "title": self.doc.metadata.get("title", ""),
                "author": self.doc.metadata.get("author", ""),
                "subject": self.doc.metadata.get("subject", ""),
                "keywords": self.doc.metadata.get("keywords", ""),
                "creator": self.doc.metadata.get("creator", ""),
                "producer": self.doc.metadata.get("producer", ""),
            }
    
    def get_page_count(self) -> int:
        """Get total number of pages"""
        return self.doc.page_count if self.doc else 0
    
    def extract_page_images(self, page_num: int) -> List[Tuple[Image.Image, Dict]]:
        """Extract all images from a specific page"""
        images = []
        
        if not self.doc or page_num >= self.doc.page_count:
            return images
        
        page = self.doc[page_num]
        image_list = page.get_images()
        
        for img_index, img in enumerate(image_list):
            try:
                # Extract image
                xref = img[0]
                pix = fitz.Pixmap(self.doc, xref)
                
                # Convert to PIL Image
                if pix.n - pix.alpha < 4:  # GRAY or RGB
                    img_data = pix.tobytes("png")
                else:  # CMYK
                    pix = fitz.Pixmap(fitz.csRGB, pix)
                    img_data = pix.tobytes("png")
                
                img_pil = Image.open(io.BytesIO(img_data))
                
                # Get image position on page
                img_rect = page.get_image_bbox(img)
                
                metadata = {
                    "page": page_num,
                    "index": img_index,
                    "bbox": (img_rect.x0, img_rect.y0, img_rect.x1, img_rect.y1),
                    "width": img_pil.width,
                    "height": img_pil.height,
                    "xref": xref
                }
                
                images.append((img_pil, metadata))
                
                pix = None  # Clean up
                
            except Exception as e:
                logger.error(f"Error extracting image {img_index} from page {page_num}: {e}")
        
        return images
    
    def extract_page_text(self, page_num: int) -> str:
        """Extract text from a specific page"""
        if not self.doc or page_num >= self.doc.page_count:
            return ""
        
        page = self.doc[page_num]
        return page.get_text()
    
    def extract_page_text_blocks(self, page_num: int) -> List[Dict]:
        """Extract text blocks with position information"""
        if not self.doc or page_num >= self.doc.page_count:
            return []
        
        page = self.doc[page_num]
        blocks = page.get_text("dict")
        
        text_blocks = []
        for block in blocks.get("blocks", []):
            if block.get("type") == 0:  # Text block
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        text_blocks.append({
                            "text": span.get("text", ""),
                            "bbox": span.get("bbox", []),
                            "font": span.get("font", ""),
                            "size": span.get("size", 0),
                            "flags": span.get("flags", 0),
                        })
        
        return text_blocks
    
    def render_page_as_image(self, page_num: int, zoom: float = 2.0) -> Optional[Image.Image]:
        """Render entire page as an image"""
        if not self.doc or page_num >= self.doc.page_count:
            return None
        
        page = self.doc[page_num]
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)
        
        img_data = pix.tobytes("png")
        img = Image.open(io.BytesIO(img_data))
        
        pix = None  # Clean up
        return img
    
    def search_text(self, search_term: str) -> List[Tuple[int, List[fitz.Rect]]]:
        """Search for text across all pages"""
        results = []
        
        if not self.doc:
            return results
        
        for page_num in range(self.doc.page_count):
            page = self.doc[page_num]
            rects = page.search_for(search_term)
            if rects:
                results.append((page_num, rects))
        
        return results
    
    def extract_chess_notation_patterns(self, page_num: int) -> List[str]:
        """Extract potential chess notation patterns from text"""
        text = self.extract_page_text(page_num)
        
        import re
        
        patterns = []
        
        # FEN pattern
        fen_pattern = r'[rnbqkpRNBQKP1-8]+\/[rnbqkpRNBQKP1-8]+\/[rnbqkpRNBQKP1-8]+\/[rnbqkpRNBQKP1-8]+\/[rnbqkpRNBQKP1-8]+\/[rnbqkpRNBQKP1-8]+\/[rnbqkpRNBQKP1-8]+\/[rnbqkpRNBQKP1-8]+\s+[wb]\s+[KQkq-]+\s+[a-h1-8-]+\s+\d+\s+\d+'
        fen_matches = re.findall(fen_pattern, text)
        patterns.extend(fen_matches)
        
        # Algebraic notation patterns
        algebraic_pattern = r'\b(?:[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?[+#]?|O-O-O|O-O|0-0-0|0-0)\b'
        algebraic_matches = re.findall(algebraic_pattern, text)
        
        # Filter for sequences that look like move lists
        if len(algebraic_matches) > 3:
            patterns.append(' '.join(algebraic_matches))
        
        return patterns
    
    def get_page_dimensions(self, page_num: int) -> Tuple[float, float]:
        """Get page dimensions"""
        if not self.doc or page_num >= self.doc.page_count:
            return (0, 0)
        
        page = self.doc[page_num]
        rect = page.rect
        return (rect.width, rect.height)