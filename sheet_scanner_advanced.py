import cv2
import numpy as np
import os
from datetime import datetime
import json
import time
import pytesseract
from PIL import Image, ImageEnhance, ImageFilter
import imutils
from scipy import ndimage
from database_manager import DatabaseManager

class AdvancedSheetScanner:
    def __init__(self, num_questions=50, options_per_question=4, 
                 student_id_digits=10, output_dir="amr_results"):
        self.num_questions = num_questions
        self.options_per_question = options_per_question
        self.student_id_digits = student_id_digits
        self.output_dir = output_dir
        self.db = DatabaseManager()
        
        # Create output directories
        os.makedirs(os.path.join(output_dir, "scanned"), exist_ok=True)
        os.makedirs(os.path.join(output_dir, "processed"), exist_ok=True)
        os.makedirs(os.path.join(output_dir, "debug"), exist_ok=True)
        
        # Configuration
        self.bubble_threshold = 0.4  # 40% fill required
        self.min_contour_area = 50
        self.max_contour_area = 5000
        
        # Template matching configuration
        self.template_size = (40, 40)  # Expected bubble size
        
    def scan_sheet(self, image_path, answer_key=None, student_id="", exam_id=None):
        """
        Complete sheet scanning with actual OpenCV processing
        """
        start_time = time.time()
        
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found: {image_path}")
        
        print(f"\nProcessing: {os.path.basename(image_path)}")
        
        # Load image
        original_image = cv2.imread(image_path)
        if original_image is None:
            raise ValueError(f"Could not load image: {image_path}")
        
        image_height, image_width = original_image.shape[:2]
        print(f"Image size: {image_width}x{image_height}")
        
        # Generate sheet ID
        sheet_id = self._generate_sheet_id(image_path)
        
        # Preprocess image
        processed_data = self._preprocess_image(original_image, sheet_id)
        
        # Detect bubbles
        bubble_data = self._detect_bubbles(processed_data['processed'])
        
        # Extract student information
        student_info = self._extract_student_info(processed_data['processed'])
        
        # Extract answers from bubbles
        detected_answers = self._extract_answers(bubble_data)
        
        # If student ID found in image, use it
        if student_info.get('student_id') and not student_id:
            student_id = student_info['student_id']
        
        # Grade answers
        results = self._grade_answers(detected_answers, answer_key, student_id)
        
        # Calculate processing time
        processing_time = int((time.time() - start_time) * 1000)
        
        # Prepare final results
        final_results = {
            'sheet_id': sheet_id,
            'student_id': student_id,
            'exam_id': exam_id,
            'original_image_path': image_path,
            'processed_image_path': processed_data.get('output_path'),
            'thumbnail_path': self._create_thumbnail(original_image, sheet_id),
            'total_questions': self.num_questions,
            'answered': results['answered'],
            'correct': results['correct'],
            'incorrect': results['incorrect'],
            'score': results['score'],
            'percentage': results['score'],
            'grade': self._calculate_grade(results['score']),
            'processing_time_ms': processing_time,
            'image_width': image_width,
            'image_height': image_height,
            'image_hash': self._calculate_image_hash(original_image),
            'rotation_correction': processed_data.get('rotation_angle', 0),
            'brightness': processed_data.get('brightness', 0),
            'contrast': processed_data.get('contrast', 0),
            'scan_quality_score': processed_data.get('quality_score', 0),
            'details': results['details'],
            'student_info': student_info,
            'bubble_statistics': bubble_data.get('statistics', {})
        }
        
        # Save to database
        sheet_db_id = self.db.save_answer_sheet(final_results)
        final_results['sheet_db_id'] = sheet_db_id
        
        # Send SMS notification if mobile number exists
        if student_id:
            student = self.db.get_student_by_id(student_id)
            if student and student.get('mobile_number'):
                self.db.send_result_notification(sheet_db_id)
        
        print(f"✅ Processing complete in {processing_time}ms")
        print(f"   Score: {results['score']:.1f}%")
        print(f"   Correct: {results['correct']}/{self.num_questions}")
        print(f"   Sheet ID: {sheet_id}")
        
        return final_results
    
    def _generate_sheet_id(self, image_path):
        """Generate unique sheet ID"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename_hash = hashlib.md5(image_path.encode()).hexdigest()[:8]
        return f"SHEET_{timestamp}_{filename_hash}"
    
    def _preprocess_image(self, image, sheet_id):
        """
        Complete image preprocessing pipeline
        """
        print("  Preprocessing image...")
        
        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Calculate brightness and contrast
        brightness = np.mean(gray)
        contrast = np.std(gray)
        
        # Enhance contrast
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
        enhanced = clahe.apply(gray)
        
        # Detect and correct rotation
        rotated, rotation_angle = self._auto_rotate(enhanced)
        
        # Remove noise
        denoised = cv2.medianBlur(rotated, 3)
        
        # Adaptive thresholding
        binary = cv2.adaptiveThreshold(denoised, 255, 
                                      cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                      cv2.THRESH_BINARY_INV, 11, 2)
        
        # Morphological operations to clean image
        kernel = np.ones((2,2), np.uint8)
        cleaned = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
        cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel)
        
        # Calculate quality score
        quality_score = self._calculate_image_quality(cleaned)
        
        # Save processed image for debugging
        debug_path = os.path.join(self.output_dir, "debug", f"{sheet_id}_processed.png")
        cv2.imwrite(debug_path, cleaned)
        
        return {
            'processed': cleaned,
            'output_path': debug_path,
            'rotation_angle': rotation_angle,
            'brightness': brightness,
            'contrast': contrast,
            'quality_score': quality_score
        }
    
    def _auto_rotate(self, image):
        """
        Automatic rotation correction using Hough Lines
        """
        # Edge detection
        edges = cv2.Canny(image, 50, 150, apertureSize=3)
        
        # Detect lines
        lines = cv2.HoughLines(edges, 1, np.pi/180, 200)
        
        if lines is not None:
            angles = []
            for line in lines[:20]:  # Check first 20 lines
                rho, theta = line[0]
                angle = np.degrees(theta) - 90
                if abs(angle) < 45:  # Only consider reasonable angles
                    angles.append(angle)
            
            if angles:
                median_angle = np.median(angles)
                if abs(median_angle) > 1:  # Only rotate if angle > 1 degree
                    rotated = imutils.rotate_bound(image, -median_angle)
                    return rotated, median_angle
        
        return image, 0
    
    def _calculate_image_quality(self, image):
        """Calculate image quality score (0-100)"""
        # Measure sharpness using variance of Laplacian
        laplacian = cv2.Laplacian(image, cv2.CV_64F)
        sharpness = laplacian.var()
        
        # Measure contrast
        contrast = np.std(image)
        
        # Combine metrics
        sharpness_score = min(sharpness / 1000, 1.0) * 50
        contrast_score = min(contrast / 50, 1.0) * 50
        
        return sharpness_score + contrast_score
    
    def _detect_bubbles(self, binary_image):
        """
        Detect bubble contours and analyze fill percentage
        """
        print("  Detecting bubbles...")
        
        # Find contours
        contours, _ = cv2.findContours(binary_image, cv2.RETR_EXTERNAL, 
                                      cv2.CHAIN_APPROX_SIMPLE)
        
        bubbles = []
        valid_contours = 0
        
        for contour in contours:
            area = cv2.contourArea(contour)
            
            # Filter by area
            if self.min_contour_area < area < self.max_contour_area:
                # Get bounding box
                x, y, w, h = cv2.boundingRect(contour)
                
                # Calculate circularity
                perimeter = cv2.arcLength(contour, True)
                if perimeter > 0:
                    circularity = 4 * np.pi * area / (perimeter * perimeter)
                else:
                    circularity = 0
                
                # Only accept circular shapes
                if circularity > 0.6:
                    # Calculate fill percentage
                    roi = binary_image[y:y+h, x:x+w]
                    total_pixels = w * h
                    filled_pixels = np.count_nonzero(roi)
                    fill_percentage = filled_pixels / total_pixels if total_pixels > 0 else 0
                    
                    # Calculate intensity
                    mean_intensity = np.mean(roi) / 255.0 if filled_pixels > 0 else 0
                    
                    bubbles.append({
                        'x': x,
                        'y': y,
                        'width': w,
                        'height': h,
                        'area': area,
                        'circularity': circularity,
                        'fill_percentage': fill_percentage,
                        'fill_intensity': mean_intensity,
                        'is_filled': fill_percentage > self.bubble_threshold,
                        'center': (x + w//2, y + h//2)
                    })
                    valid_contours += 1
        
        # Cluster bubbles by position (for grouping into questions)
        clustered_bubbles = self._cluster_bubbles(bubbles)
        
        statistics = {
            'total_contours': len(contours),
            'valid_bubbles': valid_contours,
            'filled_bubbles': sum(1 for b in bubbles if b['is_filled']),
            'avg_fill_percentage': np.mean([b['fill_percentage'] for b in bubbles]) if bubbles else 0
        }
        
        return {
            'bubbles': bubbles,
            'clustered': clustered_bubbles,
            'statistics': statistics
        }
    
    def _cluster_bubbles(self, bubbles, row_threshold=30, col_threshold=100):
        """
        Cluster bubbles into rows and columns for question identification
        """
        if not bubbles:
            return []
        
        # Sort by Y coordinate (rows)
        bubbles_sorted = sorted(bubbles, key=lambda b: b['center'][1])
        
        rows = []
        current_row = [bubbles_sorted[0]]
        
        for bubble in bubbles_sorted[1:]:
            last_bubble = current_row[-1]
            y_diff = abs(bubble['center'][1] - last_bubble['center'][1])
            
            if y_diff < row_threshold:
                current_row.append(bubble)
            else:
                rows.append(sorted(current_row, key=lambda b: b['center'][0]))
                current_row = [bubble]
        
        if current_row:
            rows.append(sorted(current_row, key=lambda b: b['center'][0]))
        
        # Now each row should contain bubbles for one question
        clustered = []
        question_num = 1
        
        for row in rows:
            if len(row) >= self.options_per_question:
                # Sort by X coordinate and take first N options
                row_sorted = sorted(row, key=lambda b: b['center'][0])
                question_bubbles = row_sorted[:self.options_per_question]
                
                clustered.append({
                    'question': question_num,
                    'bubbles': question_bubbles
                })
                question_num += 1
        
        return clustered
    
    def _extract_student_info(self, image):
        """
        Extract student information using OCR
        """
        print("  Extracting student information...")
        
        # Convert to PIL Image for OCR
        pil_image = Image.fromarray(image)
        
        # Apply OCR to top section (where student info usually is)
        width, height = pil_image.size
        info_region = (0, 0, width, height // 4)
        info_image = pil_image.crop(info_region)
        
        # Enhance for OCR
        enhancer = ImageEnhance.Contrast(info_image)
        info_image = enhancer.enhance(2.0)
        info_image = info_image.filter(ImageFilter.SHARPEN)
        
        # Perform OCR
        try:
            custom_config = r'--oem 3 --psm 6'
            text = pytesseract.image_to_string(info_image, config=custom_config)
            
            # Extract student ID (looking for patterns like "ID: 12345")
            import re
            student_id_match = re.search(r'(?:ID|Roll)[\s:]*(\d+)', text, re.IGNORECASE)
            student_id = student_id_match.group(1) if student_id_match else None
            
            # Extract name (looking for "Name:" pattern)
            name_match = re.search(r'Name[\s:]*([A-Za-z\s\.]+)', text, re.IGNORECASE)
            student_name = name_match.group(1).strip() if name_match else None
            
            return {
                'student_id': student_id,
                'student_name': student_name,
                'raw_text': text
            }
            
        except Exception as e:
            print(f"  OCR Error: {e}")
            return {}
    
    def _extract_answers(self, bubble_data):
        """
        Extract answers from clustered bubbles
        """
        answers = {}
        clustered = bubble_data.get('clustered', [])
        
        for question_data in clustered:
            question_num = question_data['question']
            bubbles = question_data['bubbles']
            
            # Find the filled bubble (if any)
            filled_bubbles = [b for b in bubbles if b['is_filled']]
            
            if len(filled_bubbles) == 1:
                # One bubble filled - normal answer
                filled_bubble = filled_bubbles[0]
                bubble_index = bubbles.index(filled_bubble)
                answer = chr(65 + bubble_index)  # A, B, C, D
                answers[question_num] = answer
            elif len(filled_bubbles) > 1:
                # Multiple bubbles filled - mark as error
                answers[question_num] = 'MULTIPLE'
            else:
                # No bubbles filled
                answers[question_num] = None
        
        return answers
    
    def _grade_answers(self, student_answers, answer_key, student_id):
        """Grade student answers against answer key"""
        if answer_key is None:
            # Create default answer key if none provided
            answer_key = {i+1: 'A' for i in range(self.num_questions)}
        
        results = {
            'student_id': student_id or f"STU_{np.random.randint(1000, 9999)}",
            'timestamp': datetime.now().isoformat(),
            'total_questions': self.num_questions,
            'answered': 0,
            'correct': 0,
            'incorrect': 0,
            'score': 0,
            'details': []
        }
        
        for q in range(1, self.num_questions + 1):
            student_answer = student_answers.get(q)
            correct_answer = answer_key.get(q, 'A')
            
            detail = {
                'question': q,
                'student_answer': student_answer,
                'correct_answer': correct_answer,
                'is_correct': False,
                'confidence': 0.9
            }
            
            if student_answer and student_answer != 'MULTIPLE':
                results['answered'] += 1
                if student_answer == correct_answer:
                    results['correct'] += 1
                    detail['is_correct'] = True
                else:
                    results['incorrect'] += 1
            elif student_answer == 'MULTIPLE':
                detail['processing_notes'] = 'Multiple bubbles filled'
                results['incorrect'] += 1
                results['answered'] += 1
            else:
                detail['processing_notes'] = 'No answer marked'
            
            results['details'].append(detail)
        
        # Calculate score
        if results['total_questions'] > 0:
            results['score'] = (results['correct'] / results['total_questions']) * 100
        
        return results
    
    def _calculate_grade(self, score):
        """Calculate grade based on score"""
        if score >= 90:
            return 'A+'
        elif score >= 80:
            return 'A'
        elif score >= 70:
            return 'B'
        elif score >= 60:
            return 'C'
        elif score >= 50:
            return 'D'
        else:
            return 'F'
    
    def _create_thumbnail(self, image, sheet_id, size=(200, 200)):
        """Create thumbnail image"""
        thumbnail = cv2.resize(image, size)
        thumb_path = os.path.join(self.output_dir, "processed", f"{sheet_id}_thumb.jpg")
        cv2.imwrite(thumb_path, thumbnail)
        return thumb_path
    
    def _calculate_image_hash(self, image):
        """Calculate perceptual hash of image"""
        # Resize to 8x8
        small = cv2.resize(image, (8, 8))
        
        # Convert to grayscale if needed
        if len(small.shape) == 3:
            small = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        
        # Calculate average
        avg = small.mean()
        
        # Create hash
        hash_val = 0
        for i in range(8):
            for j in range(8):
                hash_val = (hash_val << 1) | (1 if small[i, j] > avg else 0)
        
        return hex(hash_val)
    
    def batch_process(self, folder_path, answer_key, exam_id=None):
        """Process multiple sheets in batch"""
        if not os.path.exists(folder_path):
            raise FileNotFoundError(f"Folder not found: {folder_path}")
        
        # Get image files
        image_extensions = ['.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.tif']
        image_files = []
        
        for filename in os.listdir(folder_path):
            if any(filename.lower().endswith(ext) for ext in image_extensions):
                image_files.append(os.path.join(folder_path, filename))
        
        if not image_files:
            print("No image files found in folder")
            return []
        
        # Create batch record
        batch_id = f"BATCH_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.db.start_batch_process(batch_id, folder_path, len(image_files))
        
        print(f"\n{'='*60}")
        print(f"BATCH PROCESSING: {batch_id}")
        print(f"Total sheets: {len(image_files)}")
        print(f"{'='*60}")
        
        results = []
        processed_count = 0
        failed_count = 0
        
        for image_path in image_files:
            try:
                print(f"\nProcessing {processed_count + 1}/{len(image_files)}:")
                result = self.scan_sheet(image_path, answer_key, exam_id=exam_id)
                results.append(result)
                processed_count += 1
                
            except Exception as e:
                print(f"  ❌ Failed: {str(e)}")
                failed_count += 1
        
        # Update batch status
        if results:
            avg_score = sum(r['score'] for r in results) / len(results)
            avg_confidence = sum(r.get('scan_quality_score', 0) for r in results) / len(results)
        else:
            avg_score = 0
            avg_confidence = 0
        
        self.db.update_batch_process(batch_id, processed_count, failed_count,
                                   avg_score, avg_confidence, "completed")
        
        # Generate batch report
        self._generate_batch_report(results, batch_id)
        
        return results
    
    def _generate_batch_report(self, results, batch_id):
        """Generate batch processing report"""
        if not results:
            return
        
        report_path = os.path.join(self.output_dir, "reports", f"batch_{batch_id}.csv")
        os.makedirs(os.path.dirname(report_path), exist_ok=True)
        
        report_data = []
        for result in results:
            report_data.append({
                'Sheet ID': result['sheet_id'],
                'Student ID': result['student_id'],
                'Score (%)': f"{result['score']:.2f}",
                'Grade': result['grade'],
                'Correct': result['correct'],
                'Incorrect': result['incorrect'],
                'Answered': result['answered'],
                'Total Questions': result['total_questions'],
                'Processing Time (ms)': result['processing_time_ms'],
                'Quality Score': f"{result.get('scan_quality_score', 0):.2f}",
                'Status': 'Success'
            })
        
        import pandas as pd
        df = pd.DataFrame(report_data)
        df = df.sort_values('Score (%)', ascending=False)
        df.to_csv(report_path, index=False)
        
        print(f"\n{'='*60}")
        print("BATCH PROCESSING COMPLETE")
        print(f"{'='*60}")
        print(f"Processed: {len(results)} sheets")
        print(f"Failed: {len(results) - sum(1 for r in results if r['score'] > 0)} sheets")
        print(f"Average Score: {df['Score (%)'].astype(float).mean():.2f}%")
        print(f"Highest Score: {df['Score (%)'].astype(float).max():.2f}%")
        print(f"Lowest Score: {df['Score (%)'].astype(float).min():.2f}%")
        print(f"Report saved to: {report_path}")
        print(f"{'='*60}")
