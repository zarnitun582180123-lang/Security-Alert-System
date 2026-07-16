# 🛡️ AI-Powered Security Alert & Face Recognition System

[![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![OpenCV](https://img.shields.io/badge/OpenCV-4.x-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)](https://opencv.org/)
[![Flask](https://img.shields.io/badge/flask-%23000.svg?style=for-the-badge&logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![SQLite](https://img.shields.io/badge/SQLite-3-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://sqlite.org/)

An advanced, real-time computer vision security system designed to transform standard surveillance streams into smart, self-operating environments. Built using deep learning facial embeddings, local database synchronization, and automated alarm systems to detect and log unauthorized breaches instantly.

---

## 🚀 Key Features

* **👁️ Real-Time Facial Recognition:** Instantly detects, localizes, and recognizes registered users against structural biometric profiles utilizing OpenCV and pre-trained deep convolutional networks.
* **⚠️ Intruder Alarms & Text-To-Speech:** Employs the `pyttsx3` text-to-speech engine to issue local vocal warnings and system-level auditory alarms when unrecognized individuals are detected.
* **🛡️ Anti-Spoofing & Liveness Detection:** Incorporates physical liveness monitoring checking Eye Aspect Ratio (EAR) and facial landmark movements using `dlib` to block paper printouts or digital screen bypass attempts.
* **📊 Flask Admin Dashboard:** A fully protected web administration panel featuring:
    * **Live Metrics:** Dynamic counts of granted personnel, denied individuals, and spoofing attempts.
    * **Intruder Profiles:** Displays logged screenshots of unrecognized personnel with coordinate data and times.
    * **User Management:** Simple forms to register new users, update access profiles, and delete users.
* **📑 Automatic PDF Reporting:** Automatically compiles chronological PDF audit trails with captured face snapshots using Python's `reportlab` pipeline.

---

## 🛠️ Tech Stack & Dependencies

* **Language:** Python 3.9+
* **Computer Vision:** OpenCV (`cv2`), `face_recognition`, and `dlib` (facial landmarks)
* **Web Server Framework:** Flask (HTML5, CSS Bootstrap components, dynamic template engines)
* **Database Engine:** SQLite3 (`security_db.sqlite`)
* **Reporting Utility:** ReportLab (automated PDF generator)

---

## 📂 Project Structure

* `security.py` - Core logic for live camera processing, face landmarks, anti-spoofing verification, and vocal announcements.
* `admin_dashboard.py` - Manages Flask web servers, access sessions, database operations, and PDF compiling.
* `templates/` - Contains the HTML template layouts for user directories (`index.html`), login portals (`login.html`), audit logs (`logs.html`), and edit profiles (`update_user.html`).

---

## ⚙️ Installation & Run Instructions

### Prerequisites

Ensure you have a modern C++ compiler suite installed on your host machine to build `dlib` dependencies alongside CMake, then follow these setup steps:

### 1. Clone & Set Up
```bash
git clone [https://github.com/Hlaingminhtet-hmh/Security-Alert-System.git](https://github.com/Hlaingminhtet-hmh/Security-Alert-System.git)
cd Security-Alert-System

## 📂 Project Structure

```text
Security-Alert-System/
│
├── admin_dashboard.py    # Main Flask application with administrative routing
├── security.py           # Core security logic, scripting, and processing
├── templates/            # Frontend HTML templates
│   ├── index.html        # Main dashboard view
│   ├── login.html        # Secure admin login page
│   ├── logs.html         # Live security logs viewer
│   └── update_user.html  # User information modification interface
└── README.md             # Project documentation
