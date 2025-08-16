import cv2
import numpy as np
from PIL import Image
from typing import Optional, Dict, List, Tuple
import torch
import torch.nn as nn
import torchvision.transforms as transforms
from loguru import logger

from app.core.config import settings
from app.models.chess import PieceType, Color


class PieceClassifier:
    """Classify chess pieces in board squares"""
    
    def __init__(self):
        self.device = torch.device("cuda" if torch.cuda.is_available() and settings.USE_GPU else "cpu")
        self.model = None
        self.transform = transforms.Compose([
            transforms.Resize((64, 64)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])
        
        # Piece templates for template matching
        self.piece_templates = {}
        
        # Class mappings
        self.piece_classes = {
            0: None,  # Empty square
            1: ('pawn', 'white'),
            2: ('knight', 'white'),
            3: ('bishop', 'white'),
            4: ('rook', 'white'),
            5: ('queen', 'white'),
            6: ('king', 'white'),
            7: ('pawn', 'black'),
            8: ('knight', 'black'),
            9: ('bishop', 'black'),
            10: ('rook', 'black'),
            11: ('queen', 'black'),
            12: ('king', 'black'),
        }
        
        self._load_model()
    
    def _load_model(self):
        """Load pre-trained piece classification model"""
        try:
            model_path = f"{settings.MODEL_PATH}/{settings.PIECE_CLASSIFIER_MODEL}"
            # For now, we'll use traditional CV methods
            # In production, load a trained CNN model
            logger.info("Piece classification using traditional CV methods")
        except Exception as e:
            logger.warning(f"Could not load piece classification model: {e}")
    
    def classify_square(self, square_image: Image.Image) -> Dict:
        """Classify a single square"""
        # Try ML-based classification first
        if self.model and settings.USE_ML_DETECTION:
            result = self._classify_with_ml(square_image)
            if result and result['confidence'] > settings.CONFIDENCE_THRESHOLD:
                return result
        
        # Fallback to traditional CV methods
        return self._classify_with_cv(square_image)
    
    def classify_board(self, board_image: Image.Image) -> List[List[Optional[Dict]]]:
        """Classify all squares on the board"""
        # Divide board into 64 squares
        squares = self._extract_squares(board_image)
        
        # Classify each square
        board_state = []
        for row in range(8):
            row_state = []
            for col in range(8):
                square_idx = row * 8 + col
                square_img = squares[square_idx]
                
                classification = self.classify_square(square_img)
                row_state.append(classification)
            
            board_state.append(row_state)
        
        return board_state
    
    def _extract_squares(self, board_image: Image.Image) -> List[Image.Image]:
        """Extract 64 squares from board image"""
        squares = []
        width, height = board_image.size
        square_width = width // 8
        square_height = height // 8
        
        for row in range(8):
            for col in range(8):
                x1 = col * square_width
                y1 = row * square_height
                x2 = x1 + square_width
                y2 = y1 + square_height
                
                square = board_image.crop((x1, y1, x2, y2))
                squares.append(square)
        
        return squares
    
    def _classify_with_ml(self, square_image: Image.Image) -> Optional[Dict]:
        """Classify using machine learning model"""
        if not self.model:
            return None
        
        try:
            # Prepare image
            img_tensor = self.transform(square_image).unsqueeze(0).to(self.device)
            
            # Run inference
            with torch.no_grad():
                output = self.model(img_tensor)
                probabilities = torch.softmax(output, dim=1)
                confidence, predicted = torch.max(probabilities, 1)
            
            # Get piece info
            piece_info = self.piece_classes[predicted.item()]
            
            if piece_info is None:
                return {
                    'piece': None,
                    'color': None,
                    'confidence': confidence.item(),
                    'method': 'ml'
                }
            else:
                piece_type, color = piece_info
                return {
                    'piece': piece_type,
                    'color': color,
                    'confidence': confidence.item(),
                    'method': 'ml'
                }
        
        except Exception as e:
            logger.error(f"ML classification failed: {e}")
            return None
    
    def _classify_with_cv(self, square_image: Image.Image) -> Dict:
        """Classify using computer vision techniques"""
        # Convert to OpenCV format
        img_cv = cv2.cvtColor(np.array(square_image), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)
        
        # Check if square is empty
        if self._is_empty_square(gray):
            return {
                'piece': None,
                'color': None,
                'confidence': 0.9,
                'method': 'cv_empty'
            }
        
        # Detect piece color
        color = self._detect_piece_color(img_cv)
        
        # Detect piece type
        piece_type, confidence = self._detect_piece_type(gray, color)
        
        return {
            'piece': piece_type,
            'color': color,
            'confidence': confidence,
            'method': 'cv_detection'
        }
    
    def _is_empty_square(self, gray: np.ndarray) -> bool:
        """Check if square is empty"""
        # Calculate variance in pixel values
        variance = np.var(gray)
        
        # Empty squares typically have low variance
        if variance < 500:
            return True
        
        # Check for significant contours
        edges = cv2.Canny(gray, 50, 150)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Filter small contours
        significant_contours = [c for c in contours if cv2.contourArea(c) > 100]
        
        return len(significant_contours) == 0
    
    def _detect_piece_color(self, img: np.ndarray) -> str:
        """Detect if piece is white or black"""
        # Convert to HSV
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        
        # Calculate average brightness
        avg_brightness = np.mean(hsv[:, :, 2])
        
        # Get center region (where piece is likely to be)
        h, w = img.shape[:2]
        center = img[h//4:3*h//4, w//4:3*w//4]
        center_hsv = cv2.cvtColor(center, cv2.COLOR_BGR2HSV)
        center_brightness = np.mean(center_hsv[:, :, 2])
        
        # White pieces are generally brighter
        if center_brightness > 127:
            return 'white'
        else:
            return 'black'
    
    def _detect_piece_type(self, gray: np.ndarray, color: str) -> Tuple[str, float]:
        """Detect type of chess piece"""
        # Use shape analysis
        shape_result = self._analyze_piece_shape(gray)
        if shape_result:
            return shape_result
        
        # Use contour analysis
        contour_result = self._analyze_piece_contour(gray)
        if contour_result:
            return contour_result
        
        # Default to pawn with low confidence
        return 'pawn', 0.3
    
    def _analyze_piece_shape(self, gray: np.ndarray) -> Optional[Tuple[str, float]]:
        """Analyze piece shape characteristics"""
        # Apply threshold
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        # Find contours
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if not contours:
            return None
        
        # Get largest contour
        largest_contour = max(contours, key=cv2.contourArea)
        
        # Calculate shape features
        area = cv2.contourArea(largest_contour)
        perimeter = cv2.arcLength(largest_contour, True)
        
        if perimeter == 0:
            return None
        
        # Circularity
        circularity = 4 * np.pi * area / (perimeter * perimeter)
        
        # Aspect ratio
        x, y, w, h = cv2.boundingRect(largest_contour)
        aspect_ratio = w / h if h > 0 else 0
        
        # Solidity
        hull = cv2.convexHull(largest_contour)
        hull_area = cv2.contourArea(hull)
        solidity = area / hull_area if hull_area > 0 else 0
        
        # Classify based on features
        if circularity > 0.7:
            # Round pieces: pawn or king
            if aspect_ratio > 1.3:
                return 'king', 0.7
            else:
                return 'pawn', 0.6
        
        elif solidity < 0.7:
            # Complex shapes: knight
            return 'knight', 0.7
        
        elif aspect_ratio > 1.5:
            # Tall pieces: queen or king
            if area > gray.size * 0.3:
                return 'queen', 0.6
            else:
                return 'king', 0.6
        
        elif aspect_ratio < 0.8:
            # Wide pieces: rook
            return 'rook', 0.6
        
        else:
            # Medium complexity: bishop
            return 'bishop', 0.5
    
    def _analyze_piece_contour(self, gray: np.ndarray) -> Optional[Tuple[str, float]]:
        """Analyze piece using contour matching"""
        # Apply morphological operations to clean up
        kernel = np.ones((3, 3), np.uint8)
        processed = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel)
        
        # Find edges
        edges = cv2.Canny(processed, 30, 100)
        
        # Find contours
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if not contours:
            return None
        
        # Get largest contour
        largest_contour = max(contours, key=cv2.contourArea)
        
        # Approximate contour
        epsilon = 0.02 * cv2.arcLength(largest_contour, True)
        approx = cv2.approxPolyDP(largest_contour, epsilon, True)
        
        # Count vertices for rough classification
        num_vertices = len(approx)
        
        if num_vertices < 5:
            return 'rook', 0.5  # Simple shape
        elif num_vertices < 8:
            return 'bishop', 0.5  # Medium complexity
        elif num_vertices < 12:
            return 'pawn', 0.5  # More complex
        else:
            return 'knight', 0.6  # Very complex shape
    
    def validate_board_state(self, board_state: List[List[Optional[Dict]]]) -> Dict:
        """Validate the detected board state"""
        piece_counts = {
            'white': {'pawn': 0, 'knight': 0, 'bishop': 0, 'rook': 0, 'queen': 0, 'king': 0},
            'black': {'pawn': 0, 'knight': 0, 'bishop': 0, 'rook': 0, 'queen': 0, 'king': 0}
        }
        
        # Count pieces
        for row in board_state:
            for square in row:
                if square and square['piece']:
                    color = square['color']
                    piece = square['piece']
                    piece_counts[color][piece] += 1
        
        # Validate counts
        issues = []
        
        # Check kings
        if piece_counts['white']['king'] != 1:
            issues.append(f"Invalid white king count: {piece_counts['white']['king']}")
        if piece_counts['black']['king'] != 1:
            issues.append(f"Invalid black king count: {piece_counts['black']['king']}")
        
        # Check pawns
        if piece_counts['white']['pawn'] > 8:
            issues.append(f"Too many white pawns: {piece_counts['white']['pawn']}")
        if piece_counts['black']['pawn'] > 8:
            issues.append(f"Too many black pawns: {piece_counts['black']['pawn']}")
        
        # Check total pieces
        for color in ['white', 'black']:
            total = sum(piece_counts[color].values())
            if total > 16:
                issues.append(f"Too many {color} pieces: {total}")
        
        return {
            'valid': len(issues) == 0,
            'piece_counts': piece_counts,
            'issues': issues
        }