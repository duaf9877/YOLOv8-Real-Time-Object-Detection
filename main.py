"""
============================================================
  Real-Time Object Detection System
  COMSATS University Islamabad — BSAI 5th Semester
  Computer Vision Lab Final Project
  Author: Your Name | Reg No: FA21-BAI-XXXX
============================================================

Main entry point — launches the Tkinter GUI dashboard.
Run:  python main.py
"""

import sys
import os

# Ensure src is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from src.gui import DetectionApp
import tkinter as tk


def main():
    root = tk.Tk()
    app = DetectionApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
