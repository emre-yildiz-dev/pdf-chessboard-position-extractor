import cv2
import numpy as np
from PIL import Image
from typing import Optional, Tuple, Dict, List
import torch
import torchvision.transforms as transforms
from loguru import logger

from app.core.config import settings


class BoardDetector:
    """Detect and extract chess boards from images"""
    
    def __init__(self):
        self.device = torch.device("cuda" if torch.cuda.is_available() and settings.USE_GPU else "cpu")
        self.model = None
        self.transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])
        
        # Load model if available
        self._load_model()
    
    def _load_model(self):
        """Load pre-trained board detection model if available"""
        try:
            model_path = f"{settings.MODEL_PATH}/{settings.BOARD_DETECTOR_MODEL}"
            # For now, we'll use traditional CV methods
            # In production, load a trained YOLO or custom CNN model
            logger.info("Board detection using traditional CV methods")
        except Exception as e:
            logger.warning(f"Could not load board detection model: {e}")
    
    def detect_board(self, image: Image.Image) -> Optional[Dict]:
        """Main method to detect chess board in image"""
        # Try ML-based detection first if model is available
        if self.model and settings.USE_ML_DETECTION:
            result = self._detect_with_ml(image)
            if result:
                return result
        
        # Fallback to traditional CV methods
        return self._detect_with_cv(image)
    
    def _detect_with_ml(self, image: Image.Image) -> Optional[Dict]:
        """Detect board using machine learning model"""
        if not self.model:
            return None
        
        try:
            # Prepare image
            img_tensor = self.transform(image).unsqueeze(0).to(self.device)
            
            # Run inference
            with torch.no_grad():
                output = self.model(img_tensor)
            
            # Process output (implementation depends on model architecture)
            # For now, return None to use CV methods
            return None
            
        except Exception as e:
            logger.error(f"ML detection failed: {e}")
            return None
    
    def _detect_with_cv(self, image: Image.Image) -> Optional[Dict]:
        """Detect board using computer vision techniques"""
        # Convert to OpenCV format
        img_cv = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)
        
        # Try multiple detection strategies
        strategies = [
            self._detect_by_grid_pattern,
            self._detect_by_color_pattern,
            self._detect_by_edges,
            self._detect_by_corners
        ]
        
        for strategy in strategies:
            result = strategy(gray, img_cv)
            if result:
                return result
        
        return None
    
    def _detect_by_grid_pattern(self, gray: np.ndarray, color: np.ndarray) -> Optional[Dict]:
        """Detect 8x8 grid pattern"""
        # Apply adaptive threshold
        thresh = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                     cv2.THRESH_BINARY, 11, 2)
        
        # Detect lines
        edges = cv2.Canny(thresh, 50, 150)
        lines = cv2.HoughLinesP(edges, 1, np.pi/180, 100, minLineLength=50, maxLineGap=10)
        
        if lines is None:
            return None
        
        # Classify lines as horizontal or vertical
        h_lines, v_lines = self._classify_lines(lines)
        
        # Check for grid pattern
        if 7 <= len(h_lines) <= 10 and 7 <= len(v_lines) <= 10:
            bbox = self._lines_to_bbox(h_lines, v_lines)
            if bbox:
                return {
                    'bbox': bbox,
                    'confidence': 0.8,
                    'method': 'grid_pattern',
                    'grid_lines': (len(h_lines), len(v_lines))
                }
        
        return None
    
    def _detect_by_color_pattern(self, gray: np.ndarray, color: np.ndarray) -> Optional[Dict]:
        """Detect alternating color pattern of chess board"""
        # Convert to HSV for better color detection
        hsv = cv2.cvtColor(color, cv2.COLOR_BGR2HSV)
        
        # Define range for light and dark squares
        light_lower = np.array([0, 0, 150])
        light_upper = np.array([180, 50, 255])
        dark_lower = np.array([0, 0, 0])
        dark_upper = np.array([180, 255, 100])
        
        # Create masks
        light_mask = cv2.inRange(hsv, light_lower, light_upper)
        dark_mask = cv2.inRange(hsv, dark_lower, dark_upper)
        
        # Find connected components
        num_light, labels_light = cv2.connectedComponents(light_mask)
        num_dark, labels_dark = cv2.connectedComponents(dark_mask)
        
        # Check for approximately 32 light and 32 dark squares
        if 28 <= num_light <= 36 and 28 <= num_dark <= 36:
            # Find bounding box of all components
            combined_mask = cv2.bitwise_or(light_mask, dark_mask)
            contours, _ = cv2.findContours(combined_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if contours:
                largest_contour = max(contours, key=cv2.contourArea)
                x, y, w, h = cv2.boundingRect(largest_contour)
                
                # Check aspect ratio
                if 0.8 < w/h < 1.2 and w > settings.MIN_BOARD_SIZE:
                    return {
                        'bbox': (x, y, x+w, y+h),
                        'confidence': 0.75,
                        'method': 'color_pattern',
                        'squares_detected': (num_light, num_dark)
                    }
        
        return None
    
    def _detect_by_edges(self, gray: np.ndarray, color: np.ndarray) -> Optional[Dict]:
        """Detect board by finding strong edges"""
        # Apply bilateral filter to reduce noise while keeping edges sharp
        filtered = cv2.bilateralFilter(gray, 9, 75, 75)
        
        # Detect edges
        edges = cv2.Canny(filtered, 30, 100)
        
        # Find contours
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:5]:
            # Approximate contour
            perimeter = cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, 0.02 * perimeter, True)
            
            # Check if quadrilateral
            if len(approx) == 4:
                x, y, w, h = cv2.boundingRect(approx)
                
                # Check aspect ratio and size
                if 0.8 < w/h < 1.2 and w > settings.MIN_BOARD_SIZE:
                    return {
                        'bbox': (x, y, x+w, y+h),
                        'confidence': 0.7,
                        'method': 'edge_detection',
                        'contour_vertices': len(approx)
                    }
        
        return None
    
    def _detect_by_corners(self, gray: np.ndarray, color: np.ndarray) -> Optional[Dict]:
        """Detect board using corner detection"""
        # Try to find chessboard corners
        for pattern_size in [(7, 7), (8, 8), (6, 6)]:
            ret, corners = cv2.findChessboardCorners(
                gray, pattern_size,
                cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE
            )
            
            if ret:
                # Get bounding box of corners
                min_x = int(np.min(corners[:, 0, 0]))
                max_x = int(np.max(corners[:, 0, 0]))
                min_y = int(np.min(corners[:, 0, 1]))
                max_y = int(np.max(corners[:, 0, 1]))
                
                # Add margin
                margin = int((max_x - min_x) / (pattern_size[0] * 2))
                bbox = (
                    max(0, min_x - margin),
                    max(0, min_y - margin),
                    min(gray.shape[1], max_x + margin),
                    min(gray.shape[0], max_y + margin)
                )
                
                return {
                    'bbox': bbox,
                    'confidence': 0.9,
                    'method': 'corner_detection',
                    'pattern_size': pattern_size,
                    'corners_found': len(corners)
                }
        
        return None
    
    def _classify_lines(self, lines: np.ndarray) -> Tuple[List, List]:
        """Classify lines as horizontal or vertical"""
        h_lines = []
        v_lines = []
        
        for line in lines:
            x1, y1, x2, y2 = line[0]
            angle = np.abs(np.arctan2(y2 - y1, x2 - x1) * 180 / np.pi)
            
            if angle < 10 or angle > 170:  # Horizontal
                h_lines.append((y1 + y2) / 2)
            elif 80 < angle < 100:  # Vertical
                v_lines.append((x1 + x2) / 2)
        
        # Remove duplicates and sort
        h_lines = sorted(list(set(h_lines)))
        v_lines = sorted(list(set(v_lines)))
        
        return h_lines, v_lines
    
    def _lines_to_bbox(self, h_lines: List, v_lines: List) -> Optional[Tuple]:
        """Convert grid lines to bounding box"""
        if len(h_lines) >= 2 and len(v_lines) >= 2:
            return (
                int(v_lines[0]),
                int(h_lines[0]),
                int(v_lines[-1]),
                int(h_lines[-1])
            )
        return None
    
    def extract_board(self, image: Image.Image, detection_result: Dict) -> Image.Image:
        """Extract and normalize board region"""
        bbox = detection_result['bbox']
        board = image.crop(bbox)
        
        # Resize to standard size
        board = board.resize((400, 400), Image.LANCZOS)
        
        # Apply perspective correction if needed
        if detection_result.get('method') == 'corner_detection':
            board = self._correct_perspective(board, detection_result)
        
        return board
    
    def _correct_perspective(self, board: Image.Image, detection_result: Dict) -> Image.Image:
        """Apply perspective correction to board"""
        # This would use the corner points to dewarp the board
        # For now, return as-is
        return board
    
    def validate_board(self, board_image: Image.Image) -> float:
        """Validate that extracted region is indeed a chess board"""
        # Convert to grayscale
        gray = cv2.cvtColor(np.array(board_image), cv2.COLOR_RGB2GRAY)
        
        # Check for checkerboard pattern
        # Simple validation: count transitions in center row/column
        h, w = gray.shape
        center_row = gray[h//2, :]
        center_col = gray[:, w//2]
        
        # Count transitions (dark to light or vice versa)
        row_transitions = np.sum(np.abs(np.diff(center_row > 128)))
        col_transitions = np.sum(np.abs(np.diff(center_col > 128)))
        
        # Expect around 7-8 transitions for 8 squares
        expected_transitions = 7
        row_score = 1.0 - abs(row_transitions - expected_transitions) / expected_transitions
        col_score = 1.0 - abs(col_transitions - expected_transitions) / expected_transitions
        
        confidence = max(0, min(1, (row_score + col_score) / 2))
        
        return confidence