import os
import cv2
import numpy as np
import face_recognition
import sqlite3
from datetime import datetime
import time
import platform
import dlib
import pyttsx3
import pytz
from scipy.spatial import distance as dist

# Configuration
DB_PATH = "security_db.sqlite"
STATIC_UNKNOWN_DIR = os.path.join("static", "unknown_faces")
STATIC_USER_PHOTOS_DIR = os.path.join("static", "user_photos")
MIN_SAMPLES = 5
TARGET_SAMPLES = 25
RECOGNITION_THRESHOLD = 0.4
LOG_COOLDOWN_SECONDS = 10
FACE_QUALITY_THRESHOLD = 50
LIVENESS_THRESHOLD = 1.0
EYE_AR_THRESH = 0.2
MAX_HISTORY_FRAMES = 5

# Initialize AI Voice
engine = pyttsx3.init()
engine.setProperty('rate', 170)
engine.setProperty('volume', 1.0)

def speak(text):
    engine.say(text)
    engine.runAndWait()

# Create directories if not exists
os.makedirs(STATIC_UNKNOWN_DIR, exist_ok=True)
os.makedirs(STATIC_USER_PHOTOS_DIR, exist_ok=True)

# Initialize dlib's face detector and landmark predictor
detector = dlib.get_frontal_face_detector()
predictor = dlib.shape_predictor("shape_predictor_68_face_landmarks.dat")

# Alarm beep function
def alarm_beep(frequency=1000, duration_ms=500):
    if platform.system().lower().startswith("win"):
        try:
            import winsound
            winsound.Beep(frequency, duration_ms)
        except:
            print('\a', end='', flush=True)
    else:
        print('\a', end='', flush=True)

# Eye Aspect Ratio calculation
def eye_aspect_ratio(eye):
    A = dist.euclidean(eye[1], eye[5])
    B = dist.euclidean(eye[2], eye[4])
    C = dist.euclidean(eye[0], eye[3])
    ear = (A + B) / (2.0 * C)
    return ear

# Get facial landmarks
def get_facial_landmarks(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = detector(gray, 0)

    if len(faces) > 0:
        landmarks = predictor(gray, faces[0])
        return [(landmarks.part(i).x, landmarks.part(i).y) for i in range(68)]
    return None

# Check face quality
def check_face_quality(face_image):
    # Brightness check
    gray = cv2.cvtColor(face_image, cv2.COLOR_BGR2GRAY)
    brightness = np.mean(gray)
    if brightness < 50 or brightness > 200:
        return False

    # Sharpness check
    sharpness = cv2.Laplacian(gray, cv2.CV_64F).var()
    if sharpness < FACE_QUALITY_THRESHOLD:
        return False

    # Face alignment check
    landmarks = get_facial_landmarks(face_image)
    if not landmarks:
        return False

    return True

# Liveness detection
def check_liveness(face_image, previous_frames):
    # Optical Flow method
    if len(previous_frames) >= 2:
        prev_gray = cv2.cvtColor(previous_frames[-2], cv2.COLOR_BGR2GRAY)
        curr_gray = cv2.cvtColor(previous_frames[-1], cv2.COLOR_BGR2GRAY)

        flow = cv2.calcOpticalFlowFarneback(prev_gray, curr_gray, None, 0.5, 3, 15, 3, 5, 1.2, 0)
        magnitude = np.sqrt(flow[..., 0] ** 2 + flow[..., 1] ** 2)

        if np.mean(magnitude) < LIVENESS_THRESHOLD:
            return False

    # Eye blink detection
    landmarks = get_facial_landmarks(face_image)
    if landmarks:
        left_eye = landmarks[36:42]
        right_eye = landmarks[42:48]
        ear = (eye_aspect_ratio(left_eye) + eye_aspect_ratio(right_eye)) / 2.0
        if ear < EYE_AR_THRESH:
            return False

    return True

# Database initialization
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT NOT NULL,
                  age INTEGER,
                  roll_no TEXT,
                  face_encoding BLOB,
                  info TEXT,
                  reg_date TEXT,
                  photo_path TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS access_log
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT,
                  roll_no TEXT,
                  status TEXT,
                  timestamp TEXT,
                  image_path TEXT,
                  liveness_passed INTEGER)''')
    c.execute('''CREATE TABLE IF NOT EXISTS face_quality_metrics
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER,
                  sharpness REAL,
                  brightness REAL,
                  timestamp TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS spoofing_attempts
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  timestamp TEXT,
                  image_path TEXT)''')
    conn.commit()
    conn.close()

# Circle Progress Bar function အသစ်
def draw_circular_progress_bar(frame, progress, center_x=320, center_y=240, radius=100, thickness=20):
    # ၁။ နောက်ခံစက်ဝိုင်းခွေ (Background Circle) - မပြည့်သေးတဲ့အပိုင်း
    cv2.circle(frame, (center_x, center_y), radius, (50, 50, 50), thickness)

    # ၂။ တိုးတက်မှုပြစက်ဝိုင်းခွေ (Progress Circle) - ပြည့်လာတဲ့အပိုင်း
    # ဘယ်လိုပြည့်လာမလဲဆိုတာ ရှာဖွေရန်
    end_angle = int(360 * progress)  # 0 to 360 degrees

    # Security Design အတွက် အရောင် - စိမ်းပြာရောင် (မီးခိုးရောင်နဲ့ စိမ်းရောင်ကြား)
    progress_color = (0, 200, 100)  # (B, G, R) format

    # တိုးတက်မှုကို စက်ဝိုင်းပုံစံဆွဲပါ
    if progress > 0:  # 0% ထက်ကျော်လျှင်သာ ဆွဲမယ်
        cv2.ellipse(frame, (center_x, center_y), (radius, radius),
                    0, 0, end_angle, progress_color, thickness)

    # ၃။ ရာခိုင်နှုန်း စာသား (Percentage Text)
    progress_percent = f"{int(progress * 100)}%"

    # စာသားအရွယ်အစား ရှာဖွေရန်
    font = cv2.FONT_HERSHEY_SIMPLEX
    text_size = cv2.getTextSize(progress_percent, font, 1, 2)[0]

    # စာသားကို စက်ဝိုင်းဗဟိုမှာ ချိန်ညှိရန်
    text_x = center_x - text_size[0] // 2
    text_y = center_y + text_size[1] // 2

    # စာသားဆွဲခြင်း - Security အတွက် အဖြူရောင်
    cv2.putText(frame, progress_percent, (text_x, text_y),
                font, 1, (255, 255, 255), 2)

    # ၄။ စက်ဝိုင်းဗဟိုမှာ security icon သို့မဟုတ် lock icon လေးထည့်ချင်ရင်
    if progress >= 1.0:  # 100% ပြည့်သွားရင်
        # စိမ်းရောင်အမှတ်အသား (ခွက်ချိုး)
        cv2.line(frame, (center_x - 20, center_y),
                 (center_x - 5, center_y + 15), (0, 255, 0), 4)
        cv2.line(frame, (center_x - 5, center_y + 15),
                 (center_x + 20, center_y - 15), (0, 255, 0), 4)

# Registration completion effect
def show_registration_effect(cap, duration=3):
    start_time = time.time()
    effect_complete = False

    # Get a frame from the camera for the effect
    ret, frame = cap.read()
    if not ret:
        print("Cannot read frame for registration effect")
        return

    while not effect_complete:
        # Create a copy of the frame for the effect
        frame_effect = frame.copy()

        elapsed = time.time() - start_time
        if elapsed > duration:
            effect_complete = True
            break

        # Create a green checkmark animation
        center_x, center_y = frame_effect.shape[1] // 2, frame_effect.shape[0] // 2
        radius = int(min(frame_effect.shape[0], frame_effect.shape[1]) * 0.3 * (elapsed / duration))

        # Draw circle
        cv2.circle(frame_effect, (center_x, center_y), radius, (0, 255, 0), 8)

        # Draw checkmark when circle is almost complete
        if elapsed > duration * 0.7:
            check_progress = (elapsed - duration * 0.7) / (duration * 0.3)
            # Draw checkmark
            start_point = (center_x - radius // 2, center_y)
            mid_point = (center_x - radius // 6, center_y + radius // 2)
            end_point = (center_x + radius // 2, center_y - radius // 3)

            if check_progress < 0.5:
                # First part of checkmark
                progress_point = (
                    int(start_point[0] + (mid_point[0] - start_point[0]) * check_progress * 2),
                    int(start_point[1] + (mid_point[1] - start_point[1]) * check_progress * 2)
                )
                cv2.line(frame_effect, start_point, progress_point, (0, 255, 0), 8)
            else:
                # Complete first part and draw second part
                cv2.line(frame_effect, start_point, mid_point, (0, 255, 0), 8)
                progress_point = (
                    int(mid_point[0] + (end_point[0] - mid_point[0]) * (check_progress - 0.5) * 2),
                    int(mid_point[1] + (end_point[1] - mid_point[1]) * (check_progress - 0.5) * 2)
                )
                cv2.line(frame_effect, mid_point, progress_point, (0, 255, 0), 8)

        # Add text
        text = "Registration Complete!"
        text_size = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 1.5, 3)[0]
        text_x = center_x - text_size[0] // 2
        text_y = center_y + radius + 50
        cv2.putText(frame_effect, text, (text_x, text_y),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 0), 3)

        cv2.imshow('Registration Complete', frame_effect)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cv2.waitKey(1000)  # Show completion for 1 second
    cv2.destroyWindow('Registration Complete')

# Get head position from landmarks
def get_head_position(landmarks):
    if not landmarks:
        return "center"

    # Use nose and eyes to determine head position
    nose = landmarks[30]
    left_eye = np.mean(landmarks[36:42], axis=0)
    right_eye = np.mean(landmarks[42:48], axis=0)

    # Calculate horizontal position
    eye_center = ((left_eye[0] + right_eye[0]) // 2, (left_eye[1] + right_eye[1]) // 2)
    horizontal_diff = nose[0] - eye_center[0]

    # Calculate vertical position
    vertical_diff = nose[1] - eye_center[1]

    # Determine position
    if abs(horizontal_diff) > 20:
        return "left" if horizontal_diff < 0 else "right"
    elif vertical_diff > 15:
        return "down"
    elif vertical_diff < -15:
        return "up"
    else:
        return "center"

# Face registration with enhanced features
def register_user():
    name = input("Enter user's name: ").strip()
    if not name:
        print("Name required. Cancelling.")
        return

    age = input("Enter user's age (optional): ").strip()
    roll_no = input("Enter user's roll number (optional): ").strip()
    info = input("Enter additional info (optional): ").strip()

    speak("Starting face registration. Please move your head slowly.For security reasons, it may take a few minutes,Thank You")
    print(f"\nCollecting {TARGET_SAMPLES} face samples. Please move your head slowly.")

    # Try camera sources
    for camera_source in [0, "http://192.168.0.100:8080/video"]:
        cap = cv2.VideoCapture(camera_source)
        if cap.isOpened():
            print(f"Using camera source: {camera_source}")
            break

    if not cap.isOpened():
        print("Error: Could not open any camera.")
        return

    collected = []
    saved_photo_paths = []
    last_head_position = None
    head_positions = set()
    guidance_cooldown = 0

    try:
        while len(collected) < TARGET_SAMPLES:
            ret, frame = cap.read()
            if not ret:
                continue

            # Create a copy for display
            display_frame = frame.copy()

            # Calculate progress
            progress = len(collected) / TARGET_SAMPLES

            # Draw progress bar
            draw_circular_progress_bar(display_frame, progress,
                                       center_x=100,
                                       center_y=180,
                                       radius=60,
                                       thickness=15)

            # Face quality check
            if not check_face_quality(frame):
                cv2.putText(display_frame, "Poor quality - adjust lighting/position",
                            (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                cv2.imshow('Registration - Press Q to quit', display_frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
                continue

            # Convert to RGB and detect faces
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            face_locations = face_recognition.face_locations(rgb_frame)

            if len(face_locations) == 1:
                encodings = face_recognition.face_encodings(rgb_frame, face_locations)
                if encodings:
                    enc = encodings[0]

                    # Check if face is different enough
                    if collected:
                        dists = face_recognition.face_distance(collected, enc)
                        if np.min(dists) > 0.3:
                            collected.append(enc)
                            photo_filename = f"{name}_{len(collected)}.jpg"
                            photo_path = os.path.join(STATIC_USER_PHOTOS_DIR, photo_filename)
                            cv2.imwrite(photo_path, frame)
                            saved_photo_paths.append(f"user_photos/{photo_filename}")

                            # Draw landmarks
                            landmarks = get_facial_landmarks(frame)
                            if landmarks:
                                for (x, y) in landmarks:
                                    cv2.circle(display_frame, (x, y), 1, (0, 255, 255), -1)

                                # Get head position and guide user
                                head_position = get_head_position(landmarks)
                                head_positions.add(head_position)

                                # Give voice guidance if needed
                                if guidance_cooldown <= 0:
                                    if len(collected) < TARGET_SAMPLES // 5 and head_position != "center":
                                        speak("Please look straight ahead")
                                        guidance_cooldown = 30
                                    elif "up" not in head_positions and head_position != "up":
                                        speak("Please look up slightly")
                                        guidance_cooldown = 30
                                    elif "down" not in head_positions and head_position != "down":
                                        speak("Please look down slightly")
                                        guidance_cooldown = 30
                                    elif "left" not in head_positions and head_position != "left":
                                        speak("Please turn your head to the left")
                                        guidance_cooldown = 30
                                    elif "right" not in head_positions and head_position != "right":
                                        speak("Please turn your head to the right")
                                        guidance_cooldown = 30

                            print(f"Sample {len(collected)}/{TARGET_SAMPLES} captured.")
                        else:
                            print("Too similar - please change angle/expression")
                    else:
                        collected.append(enc)
                        photo_filename = f"{name}_1.jpg"
                        photo_path = os.path.join(STATIC_USER_PHOTOS_DIR, photo_filename)
                        cv2.imwrite(photo_path, frame)
                        saved_photo_paths.append(f"user_photos/{photo_filename}")
                        print(f"First sample captured.")

                # Draw face box
                top, right, bottom, left = face_locations[0]
                cv2.rectangle(display_frame, (left, top), (right, bottom), (0, 255, 0), 2)


                # Add head position guidance text
                if len(collected) < TARGET_SAMPLES:
                    guidance_text = "Please move your head: "
                    needed_positions = []
                    if "up" not in head_positions:
                        needed_positions.append("up")
                    if "down" not in head_positions:
                        needed_positions.append("down")
                    if "left" not in head_positions:
                        needed_positions.append("left")
                    if "right" not in head_positions:
                        needed_positions.append("right")

                    if needed_positions:
                        guidance_text += ", ".join(needed_positions)
                        cv2.putText(display_frame, guidance_text,
                                    (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
            else:
                cv2.putText(display_frame, f"Faces detected: {len(face_locations)} (need 1)",
                            (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

            # Decrease guidance cooldown
            if guidance_cooldown > 0:
                guidance_cooldown -= 1

            cv2.imshow('Registration - Press Q to quit', display_frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    finally:
        # Don't release the camera yet, we need it for the effect
        pass

    if len(collected) < MIN_SAMPLES:
        print(f"Failed: Only {len(collected)} samples (minimum {MIN_SAMPLES} required)")
        cap.release()
        cv2.destroyAllWindows()
        return

    # Save to database
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    reg_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for enc, photo_path in zip(collected, saved_photo_paths):
        c.execute(
            "INSERT INTO users (name, age, roll_no, face_encoding, info, reg_date, photo_path) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (name, age or None, roll_no or None, enc.tobytes(), info or None, reg_date, photo_path))
    conn.commit()
    conn.close()

    # Show registration complete effect
    show_registration_effect(cap)

    # Speak completion message
    speak("Registration complete. Thank you.")

    print(f"Successfully registered {name} with {len(collected)} samples")

    # Now release the camera
    cap.release()
    cv2.destroyAllWindows()

# Load known faces from database
def load_known_faces():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT name, age, roll_no, face_encoding, info, photo_path FROM users")
    rows = c.fetchall()
    conn.close()

    known_encodings = []
    known_data = []

    for row in rows:
        try:
            enc = np.frombuffer(row[3], dtype=np.float64)
            if enc.size == 128:  # Face encoding should be 128 values
                known_encodings.append(enc)
                known_data.append({
                    'name': row[0],
                    'age': row[1],
                    'roll_no': row[2],
                    'info': row[4],
                    'photo_path': row[5]
                })
        except Exception as e:
            print(f"Error loading face encoding: {e}")
            continue

    return known_encodings, known_data


# Face scanning function
def scan_face(auto_mode=True, camera_source=0):
    known_encodings, known_data = load_known_faces()
    if not known_encodings:
        print("No registered faces in database!")
        return

    print(f"Starting face scanner with {len(known_encodings)} known faces")

    cap = cv2.VideoCapture(1)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 30)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    if not cap.isOpened():
        print(f"Failed to open camera source: {camera_source}")
        return

    last_logged = {}
    frame_count = 0
    previous_frames = []

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                print("Frame read failed, reconnecting...")
                time.sleep(1)
                cap.release()
                cap = cv2.VideoCapture(1)
                continue

            frame_count += 1
            if frame_count % 3 != 0:  # Skip some frames for performance
                continue

            # Store previous frames for liveness detection
            previous_frames.append(frame.copy())
            if len(previous_frames) > MAX_HISTORY_FRAMES:
                previous_frames.pop(0)

            # Face quality check
            if not check_face_quality(frame):
                cv2.putText(frame, "", (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                cv2.imshow('Face Scanner - Press Q to quit', frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
                continue

            # Liveness check
            liveness_passed = check_liveness(frame, previous_frames)
            if not liveness_passed:
                cv2.putText(frame, "SPOOFING ATTEMPT!", (10, 60),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

                # Log spoofing attempt
                mmt = pytz.timezone("Asia/Yangon")
                timestamp = datetime.now(pytz.UTC).astimezone(mmt).strftime("%Y%m%d_%H%M%S")
                filename = f"spoof_{timestamp}.jpg"
                save_path = os.path.join(STATIC_UNKNOWN_DIR, filename)
                cv2.imwrite(save_path, frame)

                conn = sqlite3.connect(DB_PATH)
                c = conn.cursor()
                c.execute("INSERT INTO spoofing_attempts (timestamp, image_path) VALUES (?, ?)",
                          (timestamp, f"unknown_faces/{filename}"))
                conn.commit()
                conn.close()

                alarm_beep(frequency=1500, duration_ms=1000)
                cv2.imshow('Face Scanner - Press Q to quit', frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
                continue

            # Convert to RGB and detect faces
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            face_locations = face_recognition.face_locations(rgb_frame)
            face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)

            for (top, right, bottom, left), face_encoding in zip(face_locations, face_encodings):
                # Compare with known faces
                face_distances = face_recognition.face_distance(known_encodings, face_encoding)
                best_match_idx = np.argmin(face_distances)
                best_distance = face_distances[best_match_idx]

                # Draw rectangle and label
                if best_distance < RECOGNITION_THRESHOLD:
                    user = known_data[best_match_idx]
                    name = user['name']
                    roll_no = user['roll_no']
                    color = (0, 255, 0)  # Green
                    label = f"{name} ({roll_no})" if roll_no else name
                    status = "Granted"
                    db_path = None
                else:
                    name = "Unknown"
                    roll_no = None
                    color = (0, 0, 255)  # Red
                    label = "Unknown"
                    status = "Denied"

                    # Save unknown face
                    mmt = pytz.timezone("Asia/Yangon")
                    timestamp = datetime.now(pytz.UTC).astimezone(mmt).strftime("%Y%m%d_%H%M%S")
                    filename = f"unknown_{timestamp}.jpg"
                    save_path = os.path.join(STATIC_UNKNOWN_DIR, filename)
                    cv2.imwrite(save_path, frame)
                    db_path = f"unknown_faces/{filename}"

                # Log access (with cooldown)
                now = datetime.now()
                if name not in last_logged or (now - last_logged[name]).total_seconds() > LOG_COOLDOWN_SECONDS:
                    log_access(name, roll_no, status, db_path, liveness_passed)
                    last_logged[name] = now

                    if name == "Unknown":
                        print(f"UNKNOWN detected! Saved to {save_path}")
                        alarm_beep(frequency=1200, duration_ms=1000)
                    else:
                        print(f"Recognized: {name}")

                # Draw on frame
                cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
                cv2.putText(frame, label, (left, top - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

                # Draw liveness status
                liveness_text = "" if liveness_passed else "SPOOF"
                liveness_color = (0, 255, 0) if liveness_passed else (0, 0, 255)
                cv2.putText(frame, liveness_text, (left, bottom + 20),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, liveness_color, 2)

            # Show frame
            cv2.imshow('Face Scanner - Press Q to quit', frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

            if not auto_mode:
                break

    finally:
        cap.release()
        cv2.destroyAllWindows()


# Log access to database
def log_access(name, roll_no, status, image_path=None, liveness_passed=True):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    mmt = pytz.timezone("Asia/Yangon")
    timestamp = datetime.now(pytz.UTC).astimezone(mmt).strftime("%Y%m%d_%H%M%S")
    c.execute(
        "INSERT INTO access_log (name, roll_no, status, timestamp, image_path, liveness_passed) VALUES (?, ?, ?, ?, ?, ?)",
        (name, roll_no, status, timestamp, image_path, 1 if liveness_passed else 0))
    conn.commit()
    conn.close()


# Delete user
def delete_user():
    name = input("Enter exact ID of user to delete: ").strip()
    if not name:
        print("ID required.")
        return
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM users WHERE roll_no=?", (name,))
    deleted = c.rowcount
    conn.commit()
    conn.close()
    if deleted > 0:
        print(f"Deleted {deleted} entries for user '{name}'.")
    else:
        print(f"No user found with ID '{name}'.")


# View database summary
def view_database_summary():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # User count
    c.execute("SELECT COUNT(DISTINCT name) FROM users")
    user_count = c.fetchone()[0]

    # Log counts
    c.execute("SELECT COUNT(*) FROM access_log WHERE status='Granted'")
    granted = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM access_log WHERE status='Denied'")
    denied = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM spoofing_attempts")
    spoofing = c.fetchone()[0]

    print(f"\nDatabase Summary:")
    print(f"Registered users: {user_count}")
    print(f"Access logs: {granted} granted, {denied} denied")
    print(f"Spoofing attempts: {spoofing}")

    conn.close()


# Main menu
def main():
    init_db()
    while True:
        print("\n===== Security Alert System =====")
        print("1. Register new user")
        print("2. Start face scanner (continuous)")
        print("3. Test camera (single frame)")
        print("4. View database summary")
        print("5. Delete user")
        print("6. Exit")

        choice = input("Select option: ").strip()

        if choice == "1":
            register_user()
        elif choice == "2":
            scan_face(auto_mode=True, camera_source="http://10.255.202.135:8080//video")
        elif choice == "3":
            scan_face(auto_mode=False)
        elif choice == "4":
            view_database_summary()
        elif choice == "5":
            delete_user()
        elif choice == "6":
            print("Exiting...")
            break
        else:
            print("Invalid choice")

if __name__ == "__main__":
    main()