import os
import sys
sys.path.insert(0, os.path.abspath('..'))

project = 'AMR Bubble Sheet System'
copyright = '2024'
author = 'Your Name'

extensions = ['sphinx.ext.autodoc', 'sphinx.ext.napoleon']
exclude_patterns = ['_build', 'Thumbs.db', '.DS_Store']
html_theme = 'alabaster'
