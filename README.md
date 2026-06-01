<<<<<<< HEAD
# Real-Time Object Detection System
### YOLOv8 + OpenCV | COMSATS University Islamabad
**Subject:** Computer Vision | **Semester:** BSAI 5th | **Lab Final Project**

---

## 📋 Project Overview

A **production-level, real-time object detection system** that:

- Uses **YOLOv8** (Ultralytics) with the COCO pretrained model — 80 object categories
- Processes **live webcam feed** or **recorded video files**
- Displays **bounding boxes**, **class labels**, **confidence scores**, and **FPS counter**
- Provides a **Tkinter GUI dashboard** with live stats, detection table, and controls
- Counts objects **per class per frame** with an on-screen overlay panel
- Supports **adjustable confidence threshold** via a real-time slider
- Can **save annotated output video** to disk
- Includes an alternative **headless CLI mode** (pure OpenCV window)

---

## 🗂️ Project Structure

```
yolo_detection_system/
│
├── main.py               # Entry point — launches Tkinter GUI
├── run_headless.py        # Alternative: pure OpenCV window (no GUI)
├── requirements.txt       # Python dependencies
├── README.md              # This file
│
├── src/
│   ├── __init__.py
│   ├── detector.py        # YOLOv8 model wrapper, Detection data classes
│   ├── renderer.py        # OpenCV drawing: boxes, labels, HUD, FPS graph
│   ├── video_source.py    # VideoSource (webcam/file) + VideoWriter
│   └── pipeline.py        # Orchestrates detection loop in a background thread
│
├── outputs/               # Saved annotated videos (auto-created)
└── models/                # (Optional) place custom .pt weights here
```

---

## ⚙️ Setup Instructions

### Prerequisites
- Python **3.9 – 3.12**
- pip ≥ 23
- A working webcam **OR** a video file for testing
- (~500 MB free disk space for PyTorch + model download on first run)

---

### Step 1 — Clone / Download the Project

```bash
# If using git
git clone <your-repo-url>
cd yolo_detection_system

# Or extract the zip and navigate into the folder
cd yolo_detection_system
```

---

### Step 2 — Create a Virtual Environment (Recommended)

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

---

### Step 3 — Install Dependencies

```bash
pip install -r requirements.txt
```

> **CPU-only machines:** After the above, install the lightweight CPU-only PyTorch:
> ```bash
> pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
> ```

> **GPU machines (NVIDIA CUDA):** ultralytics auto-detects CUDA. No extra steps needed.

---

### Step 4 — Run the Application

#### Option A — Tkinter GUI (recommended)
```bash
python main.py
```

The GUI window opens. Use the control panel on the right to:
1. Select **Webcam** or **Video File**
2. Browse to select a file (if using Video File)
3. Choose model variant (`yolov8n` is fastest on CPU)
4. Adjust **Confidence Threshold** slider
5. Tick **Save annotated video** if needed
6. Press **▶ Start Detection**
7. Press **■ Stop** to end

#### Option B — Headless CLI (OpenCV window only)
```bash
# Webcam (index 0)
python run_headless.py

# Webcam index 1
python run_headless.py --source 1

# Video file
python run_headless.py --source path/to/video.mp4

# Save output
python run_headless.py --source video.mp4 --save

# Custom confidence + model
python run_headless.py --confidence 0.30 --model yolov8s.pt
```

**Keyboard controls (headless mode):**

| Key | Action |
|-----|--------|
| `q` or `ESC` | Quit |
| `s` | Save screenshot |
| `+` | Increase confidence by 0.05 |
| `-` | Decrease confidence by 0.05 |

---

## 🎯 Detected Object Categories (COCO — 80 classes)

The pretrained `yolov8n.pt` model detects all 80 COCO categories, including:

| # | Category | # | Category | # | Category |
|---|----------|---|----------|---|----------|
| 1 | person | 2 | bicycle | 3 | car |
| 4 | motorcycle | 5 | airplane | 6 | bus |
| 7 | train | 8 | truck | 9 | boat |
| 10 | traffic light | 11 | fire hydrant | 12 | stop sign |
| 13 | bench | 14 | bird | 15 | cat |
| 16 | dog | 17 | horse | 18 | sheep |
| 19 | cow | 20 | elephant | 21 | bear |
| 22 | zebra | 23 | giraffe | 24 | backpack |
| 25 | umbrella | 26 | handbag | 27 | bottle |
| 28 | chair | 29 | couch | 30 | laptop |
| … | … | … | … | … | … |

*(Full list: 80 COCO categories)*

---

## 🖥️ System Architecture

```
main.py
  └─► DetectionApp (gui.py)           ← Tkinter UI
        └─► DetectionPipeline (pipeline.py)  ← Background thread
              ├─► YOLODetector (detector.py) ← YOLOv8 inference
              │     └─ ultralytics YOLO
              ├─► FrameRenderer (renderer.py) ← OpenCV drawing
              └─► VideoSource / VideoWriter   ← I/O
```

### How It Works — Step by Step

1. **User opens the GUI** (`main.py` → `DetectionApp`)
2. User selects source (webcam or file), model, confidence threshold
3. On **Start**, `DetectionPipeline.start()` spawns a **background thread**
4. The thread opens the video source via `VideoSource`
5. For each frame:
   - `YOLODetector.detect(frame)` runs YOLOv8 inference → returns `FrameResult`
   - `FrameRenderer.render(frame, result)` draws boxes, labels, HUD, FPS graph
   - If saving is enabled, `VideoWriter.write()` saves the frame
   - A `PipelineStatus` object is sent back to the GUI via `root.after()` (thread-safe)
6. GUI updates the canvas, stats table, and status bar
7. User presses **Stop** → `_stop_event` is set → thread exits cleanly

---

## 📊 Performance Notes

| Model | Parameters | Speed (CPU) | mAP |
|-------|-----------|-------------|-----|
| yolov8n | 3.2M | ~15–25 FPS | 37.3 |
| yolov8s | 11.2M | ~8–15 FPS | 44.9 |
| yolov8m | 25.9M | ~4–8 FPS | 50.2 |

> Tested on Intel Core i5/i7 (8th gen). GPU performance is 3–10× faster.

---

## 🛠️ Troubleshooting

| Issue | Solution |
|-------|----------|
| `Camera not found` | Check camera index. Try `--source 1` or `--source 2` |
| `File not found` | Use absolute path for video file |
| Low FPS on CPU | Use `yolov8n.pt` (nano). Reduce resolution or confidence |
| `ModuleNotFoundError: ultralytics` | Run `pip install ultralytics` |
| `ModuleNotFoundError: PIL` | Run `pip install Pillow` |
| Black screen in GUI | Update Pillow: `pip install --upgrade Pillow` |
| Model auto-download fails | Pre-download: `python -c "from ultralytics import YOLO; YOLO('yolov8n.pt')"` |

---

## 📁 Output Files

Saved videos are stored in the `outputs/` directory:
```
outputs/
└── detection_20241215_143022.mp4
```

Screenshots (headless mode) are saved to the project root.

---

## 👨‍💻 Author

**Student Name:** ___________________
**Registration No:** FA21-BAI-____
**Subject:** Computer Vision (CS-4xx)
**Instructor:** ___________________
**University:** COMSATS University Islamabad

---

## 📜 References

- [Ultralytics YOLOv8 Docs](https://docs.ultralytics.com/)
- [OpenCV Documentation](https://docs.opencv.org/)
- [COCO Dataset](https://cocodataset.org/)
- Redmon et al., "You Only Look Once: Unified, Real-Time Object Detection", CVPR 2016
- Jocher et al., "Ultralytics YOLOv8", 2023
=======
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
>>>>>>> c37832a8e5648358b2d0c3c9be30d1ee8389fb56
