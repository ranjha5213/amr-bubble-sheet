import sqlite3
import json
from datetime import datetime
import pandas as pd
import os
import hashlib
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import pytesseract
import re

class DatabaseManager:
    def __init__(self, db_path="amr_system.db"):
        self.db_path = db_path
        self._init_database()
    
    def _init_database(self):
        """Initialize database with mobile number field"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # Create students table with mobile number
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT UNIQUE NOT NULL,
            full_name TEXT,
            mobile_number TEXT,
            email TEXT,
            class_group TEXT,
            roll_number TEXT,
            registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # Create exams table
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS exams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_code TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            exam_date DATE,
            duration_minutes INTEGER,
            total_marks INTEGER,
            passing_marks INTEGER,
            answer_key_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (answer_key_id) REFERENCES answer_keys(id)
        )
        ''')
        
        # Create answer_keys table
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS answer_keys (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            num_questions INTEGER,
            options_per_question INTEGER,
            key_data TEXT,
            created_by TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active BOOLEAN DEFAULT 1
        )
        ''')
        
        # Create exam_registrations table
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS exam_registrations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT,
            exam_id INTEGER,
            registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status TEXT DEFAULT 'registered',
            seat_number TEXT,
            attendance_status TEXT DEFAULT 'absent',
            FOREIGN KEY (student_id) REFERENCES students(student_id),
            FOREIGN KEY (exam_id) REFERENCES exams(id),
            UNIQUE(student_id, exam_id)
        )
        ''')
        
        # Create answer_sheets table with detailed info
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS answer_sheets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sheet_id TEXT UNIQUE,
            student_id TEXT,
            exam_id INTEGER,
            registration_id INTEGER,
            original_image_path TEXT,
            processed_image_path TEXT,
            thumbnail_path TEXT,
            scan_timestamp TIMESTAMP,
            total_questions INTEGER,
            answered INTEGER,
            correct INTEGER,
            incorrect INTEGER,
            score REAL,
            percentage REAL,
            grade TEXT,
            status TEXT DEFAULT 'pending',
            processing_time_ms INTEGER,
            image_width INTEGER,
            image_height INTEGER,
            image_hash TEXT,
            rotation_correction REAL,
            brightness REAL,
            contrast REAL,
            scan_quality_score REAL,
            operator_id TEXT,
            scanner_device TEXT,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(student_id),
            FOREIGN KEY (exam_id) REFERENCES exams(id),
            FOREIGN KEY (registration_id) REFERENCES exam_registrations(id)
        )
        ''')
        
        # Create sheet_results table for detailed answers
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS sheet_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            answer_sheet_id INTEGER,
            question_number INTEGER,
            student_answer TEXT,
            correct_answer TEXT,
            is_correct BOOLEAN,
            marks_awarded REAL,
            marks_total REAL,
            confidence REAL,
            bubble_coordinates TEXT, -- JSON: {x, y, width, height}
            bubble_fill_percentage REAL,
            processing_notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (answer_sheet_id) REFERENCES answer_sheets(id)
        )
        ''')
        
        # Create mobile_verifications table
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS mobile_verifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT,
            mobile_number TEXT,
            verification_code TEXT,
            verification_status TEXT DEFAULT 'pending',
            sent_at TIMESTAMP,
            verified_at TIMESTAMP,
            verification_method TEXT, -- 'sms', 'whatsapp', 'call'
            attempts INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(student_id)
        )
        ''')
        
        # Create sms_logs table
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS sms_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT,
            mobile_number TEXT,
            message_type TEXT, -- 'result', 'verification', 'notification'
            message_content TEXT,
            status TEXT DEFAULT 'pending',
            sent_at TIMESTAMP,
            delivered_at TIMESTAMP,
            delivery_status TEXT,
            provider_response TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(student_id)
        )
        ''')
        
        # Create result_notifications table
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS result_notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            answer_sheet_id INTEGER,
            student_id TEXT,
            mobile_number TEXT,
            notification_method TEXT, -- 'sms', 'whatsapp', 'email', 'app'
            notification_content TEXT,
            sent_at TIMESTAMP,
            delivered BOOLEAN DEFAULT 0,
            delivery_confirmation TEXT,
            read_receipt BOOLEAN DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (answer_sheet_id) REFERENCES answer_sheets(id),
            FOREIGN KEY (student_id) REFERENCES students(student_id)
        )
        ''')
        
        # Create indexes
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_students_mobile ON students(mobile_number)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_students_id ON students(student_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_answer_sheets_student ON answer_sheets(student_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_answer_sheets_exam ON answer_sheets(exam_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_registrations_student ON exam_registrations(student_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_sms_logs_mobile ON sms_logs(mobile_number)')
        
        conn.commit()
        conn.close()
        print("Database initialized with mobile number support")
    
    def _get_connection(self):
        """Get database connection"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    # ==================== STUDENT MANAGEMENT ====================
    
    def add_student(self, student_id, full_name, mobile_number, email="", 
                   class_group="", roll_number=""):
        """Add or update student with mobile number"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # Validate mobile number format
        if not self._validate_mobile_number(mobile_number):
            raise ValueError("Invalid mobile number format")
        
        # Check if student exists
        cursor.execute('SELECT id FROM students WHERE student_id = ?', (student_id,))
        existing = cursor.fetchone()
        
        if existing:
            # Update existing student
            cursor.execute('''
            UPDATE students 
            SET full_name = ?, mobile_number = ?, email = ?, 
                class_group = ?, roll_number = ?, updated_at = CURRENT_TIMESTAMP
            WHERE student_id = ?
            ''', (full_name, mobile_number, email, class_group, roll_number, student_id))
        else:
            # Insert new student
            cursor.execute('''
            INSERT INTO students (student_id, full_name, mobile_number, 
                                email, class_group, roll_number)
            VALUES (?, ?, ?, ?, ?, ?)
            ''', (student_id, full_name, mobile_number, email, class_group, roll_number))
        
        conn.commit()
        conn.close()
        
        return True
    
    def get_student_by_mobile(self, mobile_number):
        """Get student by mobile number"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT * FROM students 
        WHERE mobile_number = ?
        ''', (mobile_number,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return dict(row)
        return None
    
    def get_student_by_id(self, student_id):
        """Get student by ID"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT * FROM students 
        WHERE student_id = ?
        ''', (student_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return dict(row)
        return None
    
    def search_students(self, search_term):
        """Search students by name, ID, or mobile number"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        search_pattern = f"%{search_term}%"
        cursor.execute('''
        SELECT * FROM students 
        WHERE student_id LIKE ? OR full_name LIKE ? OR mobile_number LIKE ? 
        OR email LIKE ? OR class_group LIKE ?
        ORDER BY full_name
        LIMIT 50
        ''', (search_pattern, search_pattern, search_pattern, search_pattern, search_pattern))
        
        students = []
        for row in cursor.fetchall():
            students.append(dict(row))
        
        conn.close()
        return students
    
    def update_student_mobile(self, student_id, new_mobile_number):
        """Update student's mobile number"""
        if not self._validate_mobile_number(new_mobile_number):
            raise ValueError("Invalid mobile number format")
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
        UPDATE students 
        SET mobile_number = ?, updated_at = CURRENT_TIMESTAMP
        WHERE student_id = ?
        ''', (new_mobile_number, student_id))
        
        conn.commit()
        affected = cursor.rowcount
        conn.close()
        
        return affected > 0
    
    def _validate_mobile_number(self, mobile_number):
        """Validate mobile number format"""
        if not mobile_number:
            return False
        
        # Remove spaces, dashes, parentheses
        cleaned = re.sub(r'[\s\-\(\)]', '', mobile_number)
        
        # Check if it's a valid mobile number
        # Supports formats: +91XXXXXXXXXX, 91XXXXXXXXXX, 0XXXXXXXXXX, XXXXXXXXXX
        pattern = r'^(\+?\d{1,3}[- ]?)?\d{10}$'
        return re.match(pattern, cleaned) is not None
    
    # ==================== EXAM REGISTRATION ====================
    
    def register_student_for_exam(self, student_id, exam_id, seat_number=""):
        """Register student for exam"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
            INSERT OR IGNORE INTO exam_registrations 
            (student_id, exam_id, seat_number)
            VALUES (?, ?, ?)
            ''', (student_id, exam_id, seat_number))
            
            registration_id = cursor.lastrowid
            conn.commit()
            
            return registration_id
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()
    
    def get_exam_registrations(self, exam_id):
        """Get all registrations for an exam"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT r.*, s.full_name, s.mobile_number, s.email, s.class_group
        FROM exam_registrations r
        JOIN students s ON r.student_id = s.student_id
        WHERE r.exam_id = ?
        ORDER BY s.full_name
        ''', (exam_id,))
        
        registrations = []
        for row in cursor.fetchall():
            registrations.append(dict(row))
        
        conn.close()
        return registrations
    
    # ==================== ANSWER SHEET PROCESSING ====================
    
    def save_answer_sheet(self, sheet_data):
        """Save processed answer sheet with all details"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            # Check if sheet already exists
            if 'sheet_id' in sheet_data:
                cursor.execute('SELECT id FROM answer_sheets WHERE sheet_id = ?', 
                             (sheet_data['sheet_id'],))
                existing = cursor.fetchone()
                
                if existing:
                    # Update existing
                    cursor.execute('''
                    UPDATE answer_sheets 
                    SET processed_image_path = ?, thumbnail_path = ?,
                        total_questions = ?, answered = ?, correct = ?, 
                        incorrect = ?, score = ?, percentage = ?, grade = ?,
                        status = ?, processing_time_ms = ?, 
                        image_width = ?, image_height = ?, image_hash = ?,
                        rotation_correction = ?, brightness = ?, contrast = ?,
                        scan_quality_score = ?, notes = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE sheet_id = ?
                    ''', (
                        sheet_data.get('processed_image_path'),
                        sheet_data.get('thumbnail_path'),
                        sheet_data['total_questions'],
                        sheet_data['answered'],
                        sheet_data['correct'],
                        sheet_data['incorrect'],
                        sheet_data['score'],
                        sheet_data.get('percentage', sheet_data['score']),
                        sheet_data.get('grade', ''),
                        sheet_data.get('status', 'processed'),
                        sheet_data.get('processing_time_ms', 0),
                        sheet_data.get('image_width', 0),
                        sheet_data.get('image_height', 0),
                        sheet_data.get('image_hash', ''),
                        sheet_data.get('rotation_correction', 0),
                        sheet_data.get('brightness', 0),
                        sheet_data.get('contrast', 0),
                        sheet_data.get('scan_quality_score', 0),
                        sheet_data.get('notes', ''),
                        sheet_data['sheet_id']
                    ))
                    sheet_db_id = existing['id']
                else:
                    # Insert new
                    cursor.execute('''
                    INSERT INTO answer_sheets 
                    (sheet_id, student_id, exam_id, registration_id,
                     original_image_path, processed_image_path, thumbnail_path,
                     scan_timestamp, total_questions, answered, correct,
                     incorrect, score, percentage, grade, status,
                     processing_time_ms, image_width, image_height, image_hash,
                     rotation_correction, brightness, contrast,
                     scan_quality_score, operator_id, scanner_device, notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        sheet_data['sheet_id'],
                        sheet_data.get('student_id'),
                        sheet_data.get('exam_id'),
                        sheet_data.get('registration_id'),
                        sheet_data.get('original_image_path'),
                        sheet_data.get('processed_image_path'),
                        sheet_data.get('thumbnail_path'),
                        sheet_data.get('scan_timestamp', datetime.now().isoformat()),
                        sheet_data['total_questions'],
                        sheet_data['answered'],
                        sheet_data['correct'],
                        sheet_data['incorrect'],
                        sheet_data['score'],
                        sheet_data.get('percentage', sheet_data['score']),
                        sheet_data.get('grade', ''),
                        sheet_data.get('status', 'processed'),
                        sheet_data.get('processing_time_ms', 0),
                        sheet_data.get('image_width', 0),
                        sheet_data.get('image_height', 0),
                        sheet_data.get('image_hash', ''),
                        sheet_data.get('rotation_correction', 0),
                        sheet_data.get('brightness', 0),
                        sheet_data.get('contrast', 0),
                        sheet_data.get('scan_quality_score', 0),
                        sheet_data.get('operator_id', ''),
                        sheet_data.get('scanner_device', ''),
                        sheet_data.get('notes', '')
                    ))
                    sheet_db_id = cursor.lastrowid
            else:
                # Generate sheet_id
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                sheet_id = f"SHEET_{timestamp}_{hashlib.md5(str(sheet_data).encode()).hexdigest()[:8]}"
                
                cursor.execute('''
                INSERT INTO answer_sheets 
                (sheet_id, student_id, exam_id, registration_id,
                 original_image_path, processed_image_path, thumbnail_path,
                 scan_timestamp, total_questions, answered, correct,
                 incorrect, score, percentage, grade, status,
                 processing_time_ms, image_width, image_height, image_hash,
                 rotation_correction, brightness, contrast,
                 scan_quality_score, operator_id, scanner_device, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    sheet_id,
                    sheet_data.get('student_id'),
                    sheet_data.get('exam_id'),
                    sheet_data.get('registration_id'),
                    sheet_data.get('original_image_path'),
                    sheet_data.get('processed_image_path'),
                    sheet_data.get('thumbnail_path'),
                    sheet_data.get('scan_timestamp', datetime.now().isoformat()),
                    sheet_data['total_questions'],
                    sheet_data['answered'],
                    sheet_data['correct'],
                    sheet_data['incorrect'],
                    sheet_data['score'],
                    sheet_data.get('percentage', sheet_data['score']),
                    sheet_data.get('grade', ''),
                    sheet_data.get('status', 'processed'),
                    sheet_data.get('processing_time_ms', 0),
                    sheet_data.get('image_width', 0),
                    sheet_data.get('image_height', 0),
                    sheet_data.get('image_hash', ''),
                    sheet_data.get('rotation_correction', 0),
                    sheet_data.get('brightness', 0),
                    sheet_data.get('contrast', 0),
                    sheet_data.get('scan_quality_score', 0),
                    sheet_data.get('operator_id', ''),
                    sheet_data.get('scanner_device', ''),
                    sheet_data.get('notes', '')
                ))
                sheet_db_id = cursor.lastrowid
            
            # Save detailed results if available
            if 'details' in sheet_data:
                self._save_sheet_results(sheet_db_id, sheet_data['details'])
            
            conn.commit()
            return sheet_db_id
            
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()
    
    def _save_sheet_results(self, answer_sheet_id, results_details):
        """Save detailed question results"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        for detail in results_details:
            cursor.execute('''
            INSERT INTO sheet_results 
            (answer_sheet_id, question_number, student_answer,
             correct_answer, is_correct, marks_awarded, marks_total,
             confidence, bubble_coordinates, bubble_fill_percentage,
             processing_notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                answer_sheet_id,
                detail['question'],
                detail.get('student_answer'),
                detail.get('correct_answer'),
                1 if detail.get('is_correct') else 0,
                detail.get('marks_awarded', 1 if detail.get('is_correct') else 0),
                detail.get('marks_total', 1),
                detail.get('confidence', 0.9),
                json.dumps(detail.get('bubble_coordinates', {})),
                detail.get('bubble_fill_percentage', 0),
                detail.get('processing_notes', '')
            ))
        
        conn.commit()
        conn.close()
    
    # ==================== SMS & NOTIFICATION FUNCTIONS ====================
    
    def log_sms(self, student_id, mobile_number, message_type, message_content):
        """Log SMS sending attempt"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
        INSERT INTO sms_logs 
        (student_id, mobile_number, message_type, message_content)
        VALUES (?, ?, ?, ?)
        ''', (student_id, mobile_number, message_type, message_content))
        
        sms_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return sms_id
    
    def update_sms_status(self, sms_id, status, delivered_at=None, 
                         delivery_status="", provider_response=""):
        """Update SMS delivery status"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
        UPDATE sms_logs 
        SET status = ?, delivered_at = ?, 
            delivery_status = ?, provider_response = ?
        WHERE id = ?
        ''', (status, delivered_at, delivery_status, provider_response, sms_id))
        
        conn.commit()
        conn.close()
        
        return True
    
    def send_result_notification(self, answer_sheet_id, notification_method="sms"):
        """Send result notification to student"""
        # Get sheet details
        sheet = self.get_answer_sheet(answer_sheet_id)
        if not sheet:
            return False
        
        # Get student details
        student = self.get_student_by_id(sheet['student_id'])
        if not student or not student.get('mobile_number'):
            return False
        
        # Prepare notification content
        notification_content = self._prepare_result_notification(sheet, student)
        
        # Log notification
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
        INSERT INTO result_notifications 
        (answer_sheet_id, student_id, mobile_number, 
         notification_method, notification_content)
        VALUES (?, ?, ?, ?, ?)
        ''', (answer_sheet_id, student['student_id'], 
              student['mobile_number'], notification_method, 
              notification_content))
        
        notification_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        # In a real system, you would call an SMS API here
        # For now, we'll just log it
        print(f"\n[SMS Ready] To: {student['mobile_number']}")
        print(f"Message: {notification_content}")
        
        return notification_id
    
    def _prepare_result_notification(self, sheet, student):
        """Prepare SMS notification content for results"""
        grade = sheet.get('grade', 'N/A')
        percentage = sheet.get('percentage', sheet.get('score', 0))
        
        message = f"Dear {student['full_name']},\n"
        message += f"Your exam result is ready.\n"
        message += f"Score: {sheet['score']:.1f}%\n"
        message += f"Grade: {grade}\n"
        message += f"Correct: {sheet['correct']}/{sheet['total_questions']}\n"
        message += "Login to portal for detailed report."
        
        return message
    
    # ==================== REPORTING FUNCTIONS ====================
    
    def get_student_results(self, student_id, limit=10):
        """Get all results for a student"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT a.*, e.title as exam_title, e.exam_code
        FROM answer_sheets a
        LEFT JOIN exams e ON a.exam_id = e.id
        WHERE a.student_id = ?
        ORDER BY a.created_at DESC
        LIMIT ?
        ''', (student_id, limit))
        
        results = []
        for row in cursor.fetchall():
            results.append(dict(row))
        
        conn.close()
        return results
    
    def get_exam_results(self, exam_id):
        """Get all results for an exam"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT a.*, s.full_name, s.mobile_number, s.class_group, s.roll_number
        FROM answer_sheets a
        LEFT JOIN students s ON a.student_id = s.student_id
        WHERE a.exam_id = ?
        ORDER BY a.score DESC
        ''', (exam_id,))
        
        results = []
        for row in cursor.fetchall():
            results.append(dict(row))
        
        conn.close()
        return results
    
    def get_detailed_sheet_results(self, answer_sheet_id):
        """Get detailed results for a specific sheet"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # Get sheet info
        cursor.execute('SELECT * FROM answer_sheets WHERE id = ?', (answer_sheet_id,))
        sheet = cursor.fetchone()
        
        if not sheet:
            conn.close()
            return None
        
        # Get detailed results
        cursor.execute('''
        SELECT * FROM sheet_results 
        WHERE answer_sheet_id = ?
        ORDER BY question_number
        ''', (answer_sheet_id,))
        
        details = []
        for row in cursor.fetchall():
            details.append(dict(row))
        
        result = dict(sheet)
        result['details'] = details
        
        conn.close()
        return result
    
    def get_answer_sheet(self, sheet_id_or_db_id):
        """Get answer sheet by ID"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # Try as sheet_id first
        cursor.execute('SELECT * FROM answer_sheets WHERE sheet_id = ?', (sheet_id_or_db_id,))
        sheet = cursor.fetchone()
        
        if not sheet:
            # Try as database ID
            try:
                db_id = int(sheet_id_or_db_id)
                cursor.execute('SELECT * FROM answer_sheets WHERE id = ?', (db_id,))
                sheet = cursor.fetchone()
            except ValueError:
                pass
        
        conn.close()
        
        if sheet:
            return dict(sheet)
        return None
    
    # ==================== BATCH PROCESSING ====================
    
    def start_batch_process(self, batch_id, folder_path, total_sheets):
        """Start batch processing session"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
        INSERT INTO batch_processes 
        (batch_id, folder_path, total_sheets, start_time)
        VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        ''', (batch_id, folder_path, total_sheets))
        
        batch_id_db = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return batch_id_db
    
    def update_batch_process(self, batch_id, processed_sheets, failed_sheets,
                           average_score, average_confidence, status="completed"):
        """Update batch process status"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
        UPDATE batch_processes 
        SET processed_sheets = ?, failed_sheets = ?, average_score = ?,
            average_confidence = ?, status = ?, end_time = CURRENT_TIMESTAMP
        WHERE batch_id = ?
        ''', (processed_sheets, failed_sheets, average_score, 
              average_confidence, status, batch_id))
        
        conn.commit()
        conn.close()
        
        return True
    
    def get_batch_processes(self, limit=20):
        """Get recent batch processes"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT * FROM batch_processes 
        ORDER BY created_at DESC 
        LIMIT ?
        ''', (limit,))
        
        batches = []
        for row in cursor.fetchall():
            batches.append(dict(row))
        
        conn.close()
        return batches
    
    # ==================== STATISTICS ====================
    
    def get_exam_statistics(self, exam_id):
        """Get comprehensive statistics for an exam"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # Basic statistics
        cursor.execute('''
        SELECT 
            COUNT(*) as total_students,
            AVG(score) as average_score,
            MAX(score) as highest_score,
            MIN(score) as lowest_score,
            SUM(CASE WHEN score >= 50 THEN 1 ELSE 0 END) as passed,
            SUM(CASE WHEN score < 50 THEN 1 ELSE 0 END) as failed,
            AVG(processing_time_ms) as avg_processing_time,
            AVG(scan_quality_score) as avg_quality_score
        FROM answer_sheets 
        WHERE exam_id = ?
        ''', (exam_id,))
        
        stats = dict(cursor.fetchone())
        
        # Score distribution
        cursor.execute('''
        SELECT 
            CASE 
                WHEN score >= 90 THEN 'A+ (90-100)'
                WHEN score >= 80 THEN 'A (80-89)'
                WHEN score >= 70 THEN 'B (70-79)'
                WHEN score >= 60 THEN 'C (60-69)'
                WHEN score >= 50 THEN 'D (50-59)'
                ELSE 'F (<50)'
            END as grade_range,
            COUNT(*) as count
        FROM answer_sheets 
        WHERE exam_id = ?
        GROUP BY grade_range
        ORDER BY grade_range
        ''', (exam_id,))
        
        distribution = []
        for row in cursor.fetchall():
            distribution.append(dict(row))
        
        stats['distribution'] = distribution
        
        # Top performers
        cursor.execute('''
        SELECT s.full_name, a.score, a.correct, a.total_questions
        FROM answer_sheets a
        JOIN students s ON a.student_id = s.student_id
        WHERE a.exam_id = ?
        ORDER BY a.score DESC
        LIMIT 10
        ''', (exam_id,))
        
        top_performers = []
        for row in cursor.fetchall():
            top_performers.append(dict(row))
        
        stats['top_performers'] = top_performers
        
        conn.close()
        return stats
    
    def get_student_statistics(self, student_id):
        """Get statistics for a student"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT 
            COUNT(*) as total_exams,
            AVG(score) as average_score,
            MAX(score) as best_score,
            MIN(score) as worst_score,
            SUM(CASE WHEN score >= 50 THEN 1 ELSE 0 END) as exams_passed,
            AVG(processing_time_ms) as avg_processing_time
        FROM answer_sheets 
        WHERE student_id = ?
        ''', (student_id,))
        
        stats = dict(cursor.fetchone())
        
        # Recent exams
        cursor.execute('''
        SELECT a.score, a.grade, e.title, e.exam_date
        FROM answer_sheets a
        JOIN exams e ON a.exam_id = e.id
        WHERE a.student_id = ?
        ORDER BY a.created_at DESC
        LIMIT 5
        ''', (student_id,))
        
        recent_exams = []
        for row in cursor.fetchall():
            recent_exams.append(dict(row))
        
        stats['recent_exams'] = recent_exams
        
        conn.close()
        return stats
    
    # ==================== EXPORT FUNCTIONS ====================
    
    def export_exam_results_csv(self, exam_id, output_path):
        """Export exam results to CSV"""
        results = self.get_exam_results(exam_id)
        
        if not results:
            return False
        
        # Prepare data for CSV
        export_data = []
        for result in results:
            export_data.append({
                'Student ID': result['student_id'],
                'Full Name': result['full_name'],
                'Mobile Number': result['mobile_number'],
                'Class Group': result['class_group'],
                'Roll Number': result['roll_number'],
                'Score (%)': f"{result['score']:.2f}",
                'Percentage': f"{result.get('percentage', result['score']):.2f}",
                'Grade': result.get('grade', ''),
                'Correct Answers': result['correct'],
                'Incorrect Answers': result['incorrect'],
                'Total Questions': result['total_questions'],
                'Answered': result['answered'],
                'Processing Time (ms)': result['processing_time_ms'],
                'Scan Quality': f"{result.get('scan_quality_score', 0):.2f}",
                'Scan Date': result['created_at']
            })
        
        df = pd.DataFrame(export_data)
        df.to_csv(output_path, index=False, encoding='utf-8')
        
        return output_path
    
    def export_student_results_csv(self, student_id, output_path):
        """Export student's all results to CSV"""
        results = self.get_student_results(student_id, limit=1000)
        
        if not results:
            return False
        
        # Get student info
        student = self.get_student_by_id(student_id)
        
        export_data = []
        for result in results:
            export_data.append({
                'Exam Code': result.get('exam_code', ''),
                'Exam Title': result.get('exam_title', ''),
                'Score (%)': f"{result['score']:.2f}",
                'Percentage': f"{result.get('percentage', result['score']):.2f}",
                'Grade': result.get('grade', ''),
                'Correct Answers': result['correct'],
                'Incorrect Answers': result['incorrect'],
                'Total Questions': result['total_questions'],
                'Answered': result['answered'],
                'Status': result['status'],
                'Processing Time (ms)': result['processing_time_ms'],
                'Scan Date': result['created_at']
            })
        
        df = pd.DataFrame(export_data)
        
        # Add student info as first rows
        student_info = pd.DataFrame([{
            'Student ID': student_id,
            'Full Name': student.get('full_name', ''),
            'Mobile Number': student.get('mobile_number', ''),
            'Email': student.get('email', ''),
            'Class Group': student.get('class_group', '')
        }])
        
        # Combine data
        combined_df = pd.concat([student_info, df], ignore_index=True)
        combined_df.to_csv(output_path, index=False, encoding='utf-8')
        
        return output_path
    
    # ==================== BACKUP & MAINTENANCE ====================
    
    def create_backup(self, backup_path):
        """Create database backup"""
        import shutil
        shutil.copy2(self.db_path, backup_path)
        return backup_path
    
    def cleanup_old_data(self, days_old=180):
        """Cleanup data older than specified days"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cutoff_date = f"datetime('now', '-{days_old} days')"
        
        # Delete old answer sheets and related data
        cursor.execute(f'''
        DELETE FROM sheet_results 
        WHERE answer_sheet_id IN (
            SELECT id FROM answer_sheets 
            WHERE created_at < {cutdown_date}
        )
        ''')
        
        cursor.execute(f'''
        DELETE FROM answer_sheets 
        WHERE created_at < {cutoff_date}
        ''')
        
        deleted_count = cursor.rowcount
        
        # Vacuum to reclaim space
        cursor.execute('VACUUM')
        
        conn.commit()
        conn.close()
        
        return deleted_count
