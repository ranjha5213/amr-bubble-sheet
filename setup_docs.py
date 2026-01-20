#!/usr/bin/env python3
"""
Setup complete Sphinx documentation for AMR Bubble Sheet System
"""

import os
import shutil
from pathlib import Path

def create_directory_structure():
    """Create complete documentation directory structure"""
    directories = [
        'docs',
        'docs/_templates',
        'docs/_static',
        'docs/guide',
        'docs/tutorial',
        'docs/api',
        'docs/_build',
    ]
    
    for directory in directories:
        Path(directory).mkdir(exist_ok=True)
        print(f"Created directory: {directory}")
    
    return True

def initialize_sphinx():
    """Initialize Sphinx with custom configuration"""
    print("\nInitializing Sphinx documentation...")
    
    # Check if conf.py exists, if not create it
    if not os.path.exists('docs/conf.py'):
        print("Running sphinx-quickstart...")
        os.system('sphinx-quickstart docs/ --quiet --project "AMR Bubble Sheet System" --author "Your Name" --release "1.0.0"')
    
    # Overwrite with our custom conf.py
    with open('docs/conf.py', 'w') as f:
        f.write('''# Configuration file for the Sphinx documentation builder.
import os
import sys
sys.path.insert(0, os.path.abspath('..'))

project = 'AMR Bubble Sheet System'
copyright = '2024, Your Name'
author = 'Your Name'
release = '1.0.0'

extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.napoleon',
    'sphinx.ext.viewcode',
    'sphinx.ext.githubpages',
    'sphinx_rtd_theme',
]

templates_path = ['_templates']
exclude_patterns = ['_build', 'Thumbs.db', '.DS_Store']
html_theme = 'sphinx_rtd_theme'
html_static_path = ['_static']
''')
    
    print("✓ Sphinx configuration created")

def create_documentation_files():
    """Create all documentation content files"""
    
    # Create main index
    with open('docs/index.rst', 'w') as f:
        f.write('''AMR Bubble Sheet System Documentation
=========================================

Welcome to the AMR Bubble Sheet System documentation!

Contents:
---------

.. toctree::
   :maxdepth: 2
   
   installation
   quickstart
   api/index
   contributing
   changelog
''')
    
    # Create installation guide
    with open('docs/installation.rst', 'w') as f:
        f.write('''Installation Guide
==================

Step-by-step installation instructions.

1. Clone the repository
2. Install dependencies
3. Setup Tesseract OCR
4. Configure SMS (optional)
''')
    
    # Create quickstart guide
    with open('docs/quickstart.rst', 'w') as f:
        f.write('''Quick Start Guide
================

Get started quickly with the AMR System.

Basic Usage:
------------

.. code-block:: python

   from database_manager import DatabaseManager
   db = DatabaseManager()
   db.add_student("STU001", "John Doe", "+919876543210")
''')
    
    print("✓ Documentation files created")

def generate_api_docs():
    """Generate API documentation from source code"""
    print("\nGenerating API documentation from source...")
    
    modules = [
        'database_manager.py',
        'sheet_scanner_advanced.py', 
        'sms_integration.py',
        'main_app_advanced.py',
        'answer_key_manager.py',
        'sheet_generator.py'
    ]
    
    # Create module.rst files for each module
    for module in modules:
        if os.path.exists(module):
            module_name = module.replace('.py', '')
            with open(f'docs/api/{module_name}.rst', 'w') as f:
                f.write(f'''{module_name}
{'=' * len(module_name)}

.. automodule:: {module_name}
   :members:
   :undoc-members:
   :show-inheritance:
''')
            print(f"  Created: docs/api/{module_name}.rst")
    
    # Create API index
    with open('docs/api/index.rst', 'w') as f:
        f.write('''API Reference
=============

.. toctree::
   :maxdepth: 2
   
   database_manager
   sheet_scanner_advanced
   sms_integration
   answer_key_manager
   sheet_generator
''')
    
    print("✓ API documentation generated")

def build_documentation():
    """Build the documentation"""
    print("\nBuilding HTML documentation...")
    
    os.chdir('docs')
    result = os.system('make html')
    os.chdir('..')
    
    if result == 0:
        print("✅ Documentation built successfully!")
        print(f"\nView at: docs/_build/html/index.html")
    else:
        print("❌ Documentation build failed!")
    
    return result == 0

def main():
    """Main function"""
    print("AMR Bubble Sheet System - Documentation Setup")
    print("=" * 50)
    
    # Check if in correct directory
    required_files = ['database_manager.py', 'sheet_scanner_advanced.py']
    missing_files = [f for f in required_files if not os.path.exists(f)]
    
    if missing_files:
        print(f"Error: Missing required files: {missing_files}")
        print("Please run this script from the project root directory.")
        return
    
    # Setup documentation
    create_directory_structure()
    initialize_sphinx()
    create_documentation_files()
    generate_api_docs()
    
    # Ask if user wants to build
    build = input("\nBuild documentation now? (y/n): ").strip().lower()
    if build == 'y':
        build_documentation()
    
    print("\n" + "=" * 50)
    print("Documentation setup complete!")
    print("\nNext steps:")
    print("1. Review and edit the documentation files")
    print("2. Run: cd docs && make html")
    print("3. Open docs/_build/html/index.html")

if __name__ == "__main__":
    main()
