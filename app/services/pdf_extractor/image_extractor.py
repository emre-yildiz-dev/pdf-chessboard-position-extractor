import cv2
import numpy as np
from PIL import Image
from typing import List, Tuple, Optional, Dict
from loguru import logger
import pytesseract

from app.core.config import settings


class ImageExtractor:
    """Extract and process images from PDF pages"""
    
    def __init__(self):
        self.min_board_size = settings.MIN_BOARD_SIZE
        if settings.TESSERACT_CMD:
            pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD
    
    def preprocess_image(self, image: Image.Image) -> np.ndarray:
        """Preprocess image for better detection"""
        # Convert PIL to OpenCV format
        img_array = np.array(image)
        
        # Convert to grayscale if needed
        if len(img_array.shape) == 3:
            gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
        else:
            gray = img_array
        
        # Apply denoising
        denoised = cv2.fastNlMeansDenoising(gray, None, 10, 7, 21)
        
        # Enhance contrast
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(denoised)
        
        return enhanced
    
    def detect_chessboard_lines(self, image: np.ndarray) -> Optional[Tuple[np.ndarray, Dict]]:
        """Detect chessboard using line detection"""
        # Edge detection
        edges = cv2.Canny(image, 50, 150, apertureSize=3)
        
        # Detect lines using Hough transform
        lines = cv2.HoughLinesP(
            edges, 
            rho=1, 
            theta=np.pi/180, 
            threshold=100, 
            minLineLength=100, 
            maxLineGap=10
        )
        
        if lines is None:
            return None
        
        # Separate horizontal and vertical lines
        horizontal_lines = []
        vertical_lines = []
        
        for line in lines:
            x1, y1, x2, y2 = line[0]
            angle = np.abs(np.arctan2(y2 - y1, x2 - x1) * 180 / np.pi)
            
            if angle < 10 or angle > 170:  # Horizontal
                horizontal_lines.append((y1 + y2) / 2)
            elif 80 < angle < 100:  # Vertical
                vertical_lines.append((x1 + x2) / 2)
        
        # Check if we have roughly 9 lines in each direction (8 squares + borders)
        if 7 <= len(horizontal_lines) <= 11 and 7 <= len(vertical_lines) <= 11:
            # Sort lines
            horizontal_lines = sorted(set(horizontal_lines))
            vertical_lines = sorted(set(vertical_lines))
            
            # Calculate board boundaries
            if len(horizontal_lines) >= 2 and len(vertical_lines) >= 2:
                board_rect = (
                    int(vertical_lines[0]), 
                    int(horizontal_lines[0]),
                    int(vertical_lines[-1]), 
                    int(horizontal_lines[-1])
                )
                
                # Check minimum size
                width = board_rect[2] - board_rect[0]
                height = board_rect[3] - board_rect[1]
                
                if width >= self.min_board_size and height >= self.min_board_size:
                    metadata = {
                        "method": "line_detection",
                        "horizontal_lines": len(horizontal_lines),
                        "vertical_lines": len(vertical_lines),
                        "confidence": min(len(horizontal_lines) / 9, len(vertical_lines) / 9, 1.0)
                    }
                    return board_rect, metadata
        
        return None
    
    def detect_chessboard_corners(self, image: np.ndarray) -> Optional[Tuple[np.ndarray, Dict]]:
        """Detect chessboard using corner detection"""
        # Try to find chessboard corners
        ret, corners = cv2.findChessboardCorners(
            image, 
            (7, 7),  # Internal corners of 8x8 board
            cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE
        )
        
        if ret and corners is not None:
            # Refine corners
            criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001)
            corners_refined = cv2.cornerSubPix(image, corners, (11, 11), (-1, -1), criteria)
            
            # Calculate bounding box
            min_x = int(np.min(corners_refined[:, 0, 0]))
            max_x = int(np.max(corners_refined[:, 0, 0]))
            min_y = int(np.min(corners_refined[:, 0, 1]))
            max_y = int(np.max(corners_refined[:, 0, 1]))
            
            # Add margin for board edges
            margin = int((max_x - min_x) / 14)  # Roughly half square size
            board_rect = (
                max(0, min_x - margin),
                max(0, min_y - margin),
                min(image.shape[1], max_x + margin),
                min(image.shape[0], max_y + margin)
            )
            
            metadata = {
                "method": "corner_detection",
                "corners_found": len(corners),
                "confidence": 0.9
            }
            return board_rect, metadata
        
        return None
    
    def detect_chessboard_contours(self, image: np.ndarray) -> Optional[Tuple[np.ndarray, Dict]]:
        """Detect chessboard using contour detection"""
        # Threshold image
        _, binary = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        # Find contours
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if not contours:
            return None
        
        # Find largest square-like contour
        for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:5]:
            # Approximate contour
            epsilon = 0.02 * cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, epsilon, True)
            
            # Check if it's roughly square
            if len(approx) == 4:
                x, y, w, h = cv2.boundingRect(approx)
                aspect_ratio = w / h if h > 0 else 0
                
                if 0.8 < aspect_ratio < 1.2 and w >= self.min_board_size:
                    metadata = {
                        "method": "contour_detection",
                        "aspect_ratio": aspect_ratio,
                        "confidence": 0.7
                    }
                    return (x, y, x + w, y + h), metadata
        
        return None
    
    def extract_board_region(self, image: Image.Image) -> Optional[Tuple[Image.Image, Dict]]:
        """Extract chessboard region from image"""
        # Preprocess image
        processed = self.preprocess_image(image)
        
        # Try different detection methods
        detection_methods = [
            self.detect_chessboard_corners,
            self.detect_chessboard_lines,
            self.detect_chessboard_contours
        ]
        
        for method in detection_methods:
            try:
                result = method(processed)
                if result:
                    board_rect, metadata = result
                    x1, y1, x2, y2 = board_rect
                    
                    # Crop the board region from original image
                    board_image = image.crop((x1, y1, x2, y2))
                    
                    # Resize to standard size for consistent processing
                    board_image = board_image.resize((400, 400), Image.LANCZOS)
                    
                    metadata["original_bbox"] = board_rect
                    metadata["extracted_size"] = (400, 400)
                    
                    return board_image, metadata
            except Exception as e:
                logger.warning(f"Detection method {method.__name__} failed: {e}")
                continue
        
        return None
    
    def enhance_board_image(self, board_image: Image.Image) -> Image.Image:
        """Enhance board image for better piece recognition"""
        # Convert to numpy array
        img_array = np.array(board_image)
        
        # Apply sharpening
        kernel = np.array([[-1, -1, -1],
                          [-1, 9, -1],
                          [-1, -1, -1]])
        sharpened = cv2.filter2D(img_array, -1, kernel)
        
        # Adjust gamma for better contrast
        gamma = 1.2
        inv_gamma = 1.0 / gamma
        table = np.array([((i / 255.0) ** inv_gamma) * 255 
                         for i in np.arange(0, 256)]).astype("uint8")
        adjusted = cv2.LUT(sharpened, table)
        
        return Image.fromarray(adjusted)
    
    def extract_squares(self, board_image: Image.Image) -> List[Tuple[Image.Image, str]]:
        """Extract individual squares from board image"""
        squares = []
        width, height = board_image.size
        square_width = width // 8
        square_height = height // 8
        
        files = 'abcdefgh'
        ranks = '87654321'  # Top to bottom
        
        for row in range(8):
            for col in range(8):
                # Calculate square boundaries
                x1 = col * square_width
                y1 = row * square_height
                x2 = x1 + square_width
                y2 = y1 + square_height
                
                # Crop square
                square_img = board_image.crop((x1, y1, x2, y2))
                
                # Generate algebraic notation
                position = files[col] + ranks[row]
                
                squares.append((square_img, position))
        
        return squares