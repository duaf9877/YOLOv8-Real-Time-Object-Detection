# YOLOv8 Real-Time Object Detection System

A desktop-based computer vision application that performs real-time object detection using YOLOv8. The system supports webcam and video file input, displays live detections with confidence scores, tracks FPS performance, provides object statistics, and allows annotated video export through an interactive Tkinter GUI.

## Features

* Real-time object detection using YOLOv8
* Webcam and video file support
* Adjustable confidence threshold
* Live FPS monitoring
* Object counting and statistics panel
* Annotated bounding boxes and labels
* Output video recording
* Multi-threaded processing for responsive GUI
* Dark-themed interactive dashboard

## Technologies Used

* Python
* YOLOv8 (Ultralytics)
* OpenCV
* Tkinter
* NumPy

## Project Structure

* `main.py` — Application entry point
* `gui.py` — User interface
* `pipeline.py` — Detection workflow manager
* `detector.py` — YOLOv8 inference engine
* `renderer.py` — Visualization and overlays
* `video_source.py` — Webcam and video handling
* `run_headless.py` — Lightweight OpenCV-only execution

## Performance

* Real-time processing at approximately 15–25 FPS on a standard CPU
* Detection across 80 COCO dataset object categories
* Adjustable confidence threshold for balancing accuracy and sensitivity

## Applications

* Smart surveillance systems
* Traffic monitoring
* Educational computer vision demonstrations
* Automated object tracking
* AI-powered video analytics

## Author

Dua Fatima
Computer Vision Lab Final Project – Spring 2026
