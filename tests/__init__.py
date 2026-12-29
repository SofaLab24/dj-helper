"""Start them from the main folder with: python -m unittest"""
import os
import sys

# the files of the app import each other by their bare names, like the .exe does
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src'))
