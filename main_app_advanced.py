import os
import sys
import csv
from datetime import datetime
import pandas as pd
from answer_key_manager import AnswerKeyManager
from sheet_generator import SheetGenerator
from sheet_scanner_advanced import AdvancedSheetScanner
from database_manager import DatabaseManager

class AMRSystemAdvanced:
    def __init__(self):
        self.db = DatabaseManager()
        self.scanner = AdvancedSheetScanner()
        self.key_manager = AnswerKeyManager()
        self.current_exam = None
        self.current_answer_key = None
        
    def run(self):
        """Main application loop"""
        while True:
            self.show_main_menu()
            choice = input("\nSelect option (0-9): ").strip()
            
            if choice == '0':
                print("\nThank you for using AMR System. Goodbye!")
                break
            elif choice == '1':
                self.manage_students()
            elif choice == '2':
                self.manage_exams()
            elif choice == '3':
                self.manage_answer_keys()
            elif choice == '4':
                self.generate_sheets()
            elif choice == '5':
                self.scan_single_sheet()
            elif choice == '6':
                self.batch_process()
            elif choice == '7':
                self.view_results()
            elif choice == '8':
                self.send_notifications()
            elif choice == '9':
                self.system_tools()
            else:
                print("Invalid choice. Please try again.")
    
    def show_main_menu(self):
        """Display main menu"""
        print("\n" + "="*70)
        print("ADVANCED AMR BUBBLE SHEET SYSTEM WITH MOBILE SUPPORT")
        print("="*70)
        print("1. Student Management (Add/Update with Mobile Numbers)")
        print("2. Exam Management")
        print("3. Answer Key Management")
        print("4. Generate Bubble Sheets")
        print("5. Scan & Process Single Sheet")
        print("6. Batch Process Multiple Sheets")
        print("7. View Results & Reports")
        print("8. Send SMS Notifications")
        print("9. System Tools")
        print("0. Exit")
        print("-"*70)
        
        # Show current status
        if self.current_exam:
            print(f"\nCurrent Exam: {self.current_exam['title']}")
        if self.current_answer_key:
            print(f"Current Answer Key: {len(self.current_answer_key)} questions")
    
    # ==================== STUDENT MANAGEMENT ====================
    
    def manage_students(self):
        """Student management menu"""
        while True:
            print("\n" + "="*60)
            print("STUDENT MANAGEMENT")
            print("="*60)
            print("1. Add New Student")
            print("2. Update Student Information")
            print("3. Search Student")
            print("4. Import Students from CSV")
            print("5. Export Students to CSV")
            print("6. View All Students")
            print("0. Back to Main Menu")
            print("-"*60)
            
            choice = input("\nSelect option: ").strip()
            
            if choice == '0':
                break
            elif choice == '1':
                self.add_student()
            elif choice == '2':
                self.update_student()
            elif choice == '3':
                self.search_student()
            elif choice == '4':
                self.import_students_csv()
            elif choice == '5':
                self.export_students_csv()
            elif choice == '6':
                self.view_all_students()
            else:
                print("Invalid choice")
    
    def add_student(self):
        """Add new student with mobile number"""
        print("\n" + "="*60)
        print("ADD NEW STUDENT")
        print("="*60)
        
        student_id = input("Student ID: ").strip()
        if not student_id:
            print("Student ID is required!")
            return
        
        # Check if student already exists
        existing = self.db.get_student_by_id(student_id)
        if existing:
            print(f"Student {student_id} already exists!")
            update = input("Update information? (y/n): ").strip().lower()
            if update != 'y':
                return
        
        full_name = input("Full Name: ").strip()
        mobile_number = input("Mobile Number: ").strip()
        email = input("Email (optional): ").strip()
        class_group = input("Class/Group: ").strip()
        roll_number = input("Roll Number (optional): ").strip()
        
        try:
            self.db.add_student(student_id, full_name, mobile_number, 
                              email, class_group, roll_number)
            print(f"\n✅ Student '{full_name}' added successfully!")
            print(f"   ID: {student_id}")
            print(f"   Mobile: {mobile_number}")
        except Exception as e:
            print(f"\n❌ Error: {str(e)}")
    
    def update_student(self):
        """Update student information"""
        student_id = input("\nEnter Student ID to update: ").strip()
        if not student_id:
            print("Student ID required!")
            return
        
        student = self.db.get_student_by_id(student_id)
        if not student:
            print(f"Student {student_id} not found!")
            return
        
        print(f"\nCurrent information for {student['full_name']}:")
        print(f"Mobile: {student.get('mobile_number', 'Not set')}")
        print(f"Email: {student.get('email', 'Not set')}")
        print(f"Class: {student.get('class_group', 'Not set')}")
        
        print("\nEnter new information (press Enter to keep current):")
        full_name = input(f"Full Name [{student['full_name']}]: ").strip()
        mobile_number = input(f"Mobile Number [{student.get('mobile_number', '')}]: ").strip()
        email = input(f"Email [{student.get('email', '')}]: ").strip()
        class_group = input(f"Class/Group [{student.get('class_group', '')}]: ").strip()
        roll_number = input(f"Roll Number [{student.get('roll_number', '')}]: ").strip()
        
        # Use current values if new ones are empty
        full_name = full_name or student['full_name']
        mobile_number = mobile_number or student.get('mobile_number', '')
        email = email or student.get('email', '')
        class_group = class_group or student.get('class_group', '')
        roll_number = roll_number or student.get('roll_number', '')
        
        try:
            self.db.add_student(student_id, full_name, mobile_number, 
                              email, class_group, roll_number)
            print("\n✅ Student information updated successfully!")
        except Exception as e:
            print(f"\n❌ Error: {str(e)}")
    
    def search_student(self):
        """Search for students"""
        search_term = input("\nEnter search term (ID, Name, Mobile, Class): ").strip()
        if not search_term:
            print("Please enter a search term")
            return
        
        results = self.db.search_students(search_term)
        
        if not results:
            print("No students found matching your search.")
            return
        
        print(f"\nFound {len(results)} students:")
        print("-"*80)
        print(f"{'ID':<12} {'Name':<25} {'Mobile':<15} {'Class':<10} {'Email':<20}")
        print("-"*80)
        
        for student in results[:20]:  # Show first 20
            print(f"{student['student_id']:<12} {student['full_name'][:24]:<25} "
                  f"{student.get('mobile_number', '')[:14]:<15} "
                  f"{student.get('class_group', '')[:9]:<10} "
                  f"{student.get('email', '')[:19]:<20}")
    
    def import_students_csv(self):
        """Import students from CSV file"""
        file_path = input("\nEnter CSV file path: ").strip()
        if not os.path.exists(file_path):
            print("File not found!")
            return
        
        try:
            df = pd.read_csv(file_path)
            
            # Check required columns
            required_cols = ['student_id', 'full_name', 'mobile_number']
            missing_cols = [col for col in required_cols if col not in df.columns]
            
            if missing_cols:
                print(f"Missing required columns: {missing_cols}")
                return
            
            success_count = 0
            error_count = 0
            
            print("\nImporting students...")
            for _, row in df.iterrows():
                try:
                    self.db.add_student(
                        str(row['student_id']),
                        str(row['full_name']),
                        str(row['mobile_number']),
                        str(row.get('email', '')),
                        str(row.get('class_group', '')),
                        str(row.get('roll_number', ''))
                    )
                    success_count += 1
                except Exception as e:
                    print(f"Error importing {row.get('student_id', 'Unknown')}: {str(e)}")
                    error_count += 1
            
            print(f"\n✅ Import complete!")
            print(f"   Successfully imported: {success_count}")
            print(f"   Failed: {error_count}")
            
        except Exception as e:
            print(f"❌ Error reading CSV: {str(e)}")
    
    def export_students_csv(self):
        """Export students to CSV"""
        output_dir = "exports"
        os.makedirs(output_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_path = os.path.join(output_dir, f"students_export_{timestamp}.csv")
        
        # Get all students (you might want to add pagination for large datasets)
        # For now, we'll use search with empty term to get all
        students = self.db.search_students("")
        
        if not students:
            print("No students to export!")
            return
        
        # Prepare data for CSV
        export_data = []
        for student in students:
            export_data.append({
                'student_id': student['student_id'],
                'full_name': student['full_name'],
                'mobile_number': student.get('mobile_number', ''),
                'email': student.get('email', ''),
                'class_group': student.get('class_group', ''),
                'roll_number': student.get('roll_number', ''),
                'registration_date': student.get('registration_date', ''),
                'created_at': student['created_at']
            })
        
        df = pd.DataFrame(export_data)
        df.to_csv(output_path, index=False, encoding='utf-8')
        
        print(f"\n✅ Exported {len(students)} students to:")
        print(f"   {output_path}")
    
    def view_all_students(self):
        """View all students"""
        students = self.db.search_students("")
        
        if not students:
            print("No students in database!")
            return
        
        print(f"\nTotal Students: {len(students)}")
        print("-"*100)
        print(f"{'No.':<4} {'ID':<12} {'Name':<25} {'Mobile':<15} {'Class':<10} {'Email':<25}")
        print("-"*100)
        
        for i, student in enumerate(students[:50], 1):  # Show first 50
            print(f"{i:<4} {student['student_id']:<12} {student['full_name'][:24]:<25} "
                  f"{student.get('mobile_number', '')[:14]:<15} "
                  f"{student.get('class_group', '')[:9]:<10} "
                  f"{student.get('email', '')[:24]:<25}")
        
        if len(students) > 50:
            print(f"\n... and {len(students) - 50} more students")
    
    # ==================== EXAM MANAGEMENT ====================
    
    def manage_exams(self):
        """Exam management menu"""
        while True:
            print("\n" + "="*60)
            print("EXAM MANAGEMENT")
            print("="*60)
            print("1. Create New Exam")
            print("2. View All Exams")
            print("3. Load Exam")
            print("4. Register Students for Exam")
            print("5. View Exam Registrations")
            print("0. Back to Main Menu")
            
            choice = input("\nSelect option: ").strip()
            
            if choice == '0':
                break
            elif choice == '1':
                self.create_exam()
            elif choice == '2':
                self.view_exams()
            elif choice == '3':
                self.load_exam()
            elif choice == '4':
                self.register_students_exam()
            elif choice == '5':
                self.view_exam_registrations()
    
    def create_exam(self):
        """Create new exam"""
        print("\n" + "="*60)
        print("CREATE NEW EXAM")
        print("="*60)
        
        exam_code = input("Exam Code (unique): ").strip()
        title = input("Exam Title: ").strip()
        description = input("Description: ").strip()
        exam_date = input("Exam Date (YYYY-MM-DD): ").strip()
        
        try:
            duration = int(input("Duration (minutes): ").strip())
            total_marks = int(input("Total Marks: ").strip())
            passing_marks = int(input("Passing Marks: ").strip())
        except ValueError:
            print("Please enter valid numbers!")
            return
        
        # Create exam in database
        conn = self.db._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
            INSERT INTO exams (exam_code, title, description, exam_date,
                             duration_minutes, total_marks, passing_marks)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (exam_code, title, description, exam_date, 
                 duration, total_marks, passing_marks))
            
            exam_id = cursor.lastrowid
            conn.commit()
            
            self.current_exam = {
                'id': exam_id,
                'exam_code': exam_code,
                'title': title,
                'description': description
            }
            
            print(f"\n✅ Exam created successfully!")
            print(f"   Exam ID: {exam_id}")
            print(f"   Code: {exam_code}")
            print(f"   Title: {title}")
            
        except sqlite3.IntegrityError:
            print(f"\n❌ Exam code '{exam_code}' already exists!")
        except Exception as e:
            print(f"\n❌ Error: {str(e)}")
        finally:
            conn.close()
    
    # ==================== SMS NOTIFICATIONS ====================
    
    def send_notifications(self):
        """Send SMS notifications menu"""
        while True:
            print("\n" + "="*60)
            print("SMS NOTIFICATIONS")
            print("="*60)
            print("1. Send Result Notification")
            print("2. Send Bulk Notifications")
            print("3. View SMS Logs")
            print("4. Send Custom Message")
            print("0. Back to Main Menu")
            
            choice = input("\nSelect option: ").strip()
            
            if choice == '0':
                break
            elif choice == '1':
                self.send_result_notification()
            elif choice == '2':
                self.send_bulk_notifications()
            elif choice == '3':
                self.view_sms_logs()
            elif choice == '4':
                self.send_custom_message()
    
    def send_result_notification(self):
        """Send result notification to specific student"""
        sheet_id = input("\nEnter Sheet ID: ").strip()
        if not sheet_id:
            print("Sheet ID required!")
            return
        
        # Get sheet from database
        sheet = self.db.get_answer_sheet(sheet_id)
        if not sheet:
            print("Sheet not found!")
            return
        
        # Send notification
        notification_id = self.db.send_result_notification(sheet['id'])
        
        if notification_id:
            print(f"\n✅ Notification sent! (ID: {notification_id})")
        else:
            print("\n❌ Failed to send notification")
    
    def send_bulk_notifications(self):
        """Send notifications to multiple students"""
        if not self.current_exam:
            print("\nPlease load an exam first!")
            return
        
        exam_id = self.current_exam['id']
        results = self.db.get_exam_results(exam_id)
        
        if not results:
            print("No results found for this exam!")
            return
        
        print(f"\nFound {len(results)} students with results")
        print("Sending notifications...")
        
        success_count = 0
        failed_count = 0
        
        for result in results:
            try:
                notification_id = self.db.send_result_notification(result['id'])
                if notification_id:
                    success_count += 1
                    print(f"  ✅ Sent to {result.get('full_name', 'Unknown')}")
                else:
                    failed_count += 1
                    print(f"  ❌ Failed for {result.get('full_name', 'Unknown')}")
            except Exception as e:
                failed_count += 1
                print(f"  ❌ Error for {result.get('full_name', 'Unknown')}: {str(e)}")
        
        print(f"\n✅ Bulk notifications complete!")
        print(f"   Successful: {success_count}")
        print(f"   Failed: {failed_count}")
    
    def view_sms_logs(self):
        """View SMS sending logs"""
        conn = self.db._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
        SELECT * FROM sms_logs 
        ORDER BY created_at DESC 
        LIMIT 50
        ''')
        
        logs = []
        for row in cursor.fetchall():
            logs.append(dict(row))
        
        conn.close()
        
        if not logs:
            print("No SMS logs found!")
            return
        
        print(f"\nSMS Logs (last 50):")
        print("-"*100)
        print(f"{'Date':<20} {'Mobile':<15} {'Type':<12} {'Status':<10} {'Message'}")
        print("-"*100)
        
        for log in logs:
            date = log['created_at'][:19] if log['created_at'] else 'N/A'
            mobile = log['mobile_number'][:14] if log['mobile_number'] else 'N/A'
            msg_type = log['message_type'][:11] if log['message_type'] else 'N/A'
            status = log['status'][:9] if log['status'] else 'N/A'
            message = log['message_content'][:40] + '...' if len(log['message_content']) > 40 else log['message_content']
            
            print(f"{date:<20} {mobile:<15} {msg_type:<12} {status:<10} {message}")

def main():
    """Main entry point"""
    print("\n" + "="*70)
    print("ADVANCED AMR SYSTEM WITH MOBILE NUMBER SUPPORT")
    print("="*70)
    print("Initializing system...")
    
    system = AMRSystemAdvanced()
    system.run()

if __name__ == "__main__":
    main()
