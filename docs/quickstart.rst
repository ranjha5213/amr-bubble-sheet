Quick Start Guide
=================

Basic Usage
-----------

.. code-block:: python

   from database_manager import DatabaseManager
   from sheet_scanner_advanced import AdvancedSheetScanner
   
   # Add student
   db = DatabaseManager()
   db.add_student("STU001", "John Doe", "+919876543210")
   
   # Scan sheet
   scanner = AdvancedSheetScanner()
   result = scanner.scan_sheet("sheet.jpg", {1: 'A', 2: 'B'}, "STU001")
   print(f"Score: {result['score']}%")
