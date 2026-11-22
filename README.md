# Gesture-Controlled Music Player

A computer vision-based music player that allows users to control music playback using hand gestures captured through a webcam. Built using Python, OpenCV, MediaPipe, and Pygame, the application provides a touchless music control experience without requiring a keyboard or mouse.

## 1. Project Overview

The application captures live webcam video and processes each frame to detect hand landmarks. It analyzes finger positions to recognize predefined gestures and converts them into music playback commands.

Audio playback is managed locally using Pygame, allowing the application to work without an internet connection.

## 2. Key Features

- Real-time hand gesture recognition using a webcam.
- Touchless music playback control.
- Support for multiple MP3 audio files.
- Hand landmark detection using MediaPipe.
- Dynamic gesture recognition with visual feedback.
- Displays the detected gesture and playback status.
- Shows the currently playing song name.
- Lightweight application that runs locally without internet access.

## 3. How the System Works

The application follows a real-time computer vision processing pipeline.

**Step 1: Webcam Capture**

OpenCV captures live video frames from the webcam.

**Step 2: Image Processing**

Captured frames are processed and converted from BGR to RGB format for MediaPipe.

**Step 3: Hand Detection**

MediaPipe Hand Landmarker identifies 21 landmarks on the detected hand.

**Step 4: Gesture Recognition**

The application analyzes finger positions and determines which predefined gesture is being performed.

**Step 5: Command Mapping**

Recognized gestures are mapped to music playback actions.

**Step 6: Audio Playback**

Pygame Mixer executes the corresponding audio commands, including play, pause, next, and previous.

## 4. Gesture Mapping

The application supports the following hand gestures:

| Hand Gesture | Action |
|---|---|
| Thumbs Up | Play / Pause |
| Only Index Finger Raised | Next Song |
| Index and Middle Fingers Raised | Previous Song |

## 5. Project Structure

```text
gesture-music-player/
│
├── GestureController.py
├── hand_landmarker.task
├── requirements.txt
│
└── songs/
    ├── song1.mp3
    ├── song2.mp3
    └── song3.mp3
```

**File Description:**

- `GestureController.py` – Main application containing webcam processing, hand tracking, gesture recognition, and music controls.
- `hand_landmarker.task` – MediaPipe hand landmark detection model.
- `requirements.txt` – Python dependencies.
- `songs/` – Directory containing MP3 audio files.

## 6. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Main application development |
| OpenCV | Webcam access and image processing |
| MediaPipe | Real-time hand detection and landmark tracking |
| Pygame | Audio playback and music controls |
| NumPy | Numerical operations and data processing |

## 7. Dependencies

Install the required Python libraries using:

```bash
pip install -r requirements.txt
```

Alternatively, install them individually:

```bash
pip install opencv-python mediapipe pygame numpy
```

## 8. Installation and Setup

### Step 1: Clone the Repository

```bash
git clone <your-repo-link>
```

Navigate to the project directory:

```bash
cd gesture-music-player
```

### Step 2: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 3: Add Music Files

Place your MP3 audio files inside the `songs` directory.

### Step 4: Add the Hand Detection Model

Ensure that `hand_landmarker.task` is available in the project root directory.

## 9. Running the Application

Execute the following command:

```bash
python GestureController.py
```

Once the application starts:

1. The webcam window opens.
2. The system begins detecting hand movements.
3. Recognized gestures are displayed on the screen.
4. Music playback is controlled through the detected gestures.

## 10. User Interface

The application displays real-time information through an OpenCV window.

The interface includes:

- Detected hand gesture.
- Current playback status, such as Playing or Paused.
- Currently selected song name.
- Visual feedback based on recognized gestures.

## 11. Technical Implementation

### Hand Detection

The application uses the MediaPipe Hand Landmarker model to detect and track 21 hand landmarks.

These landmarks represent important hand positions, including:

- Wrist.
- Finger joints.
- Fingertips.

The landmark coordinates are used to analyze finger positions and identify gestures.

### Gesture Recognition Logic

Gesture recognition is based on the relative positions of finger landmarks.

The application compares fingertip and joint coordinates to determine whether individual fingers are raised or lowered.

The recognized finger combinations are then matched with predefined music control commands.

### Audio Control

Pygame Mixer handles local audio playback.

The application supports:

- Play music.
- Pause playback.
- Resume playback.
- Switch to the next song.
- Switch to the previous song.

## 12. Limitations

- Currently supports MP3 audio files.
- Requires a functional webcam.
- Gesture recognition accuracy may decrease under poor lighting conditions.
- Hand detection requires the hand to remain reasonably visible.
- The application currently supports tracking one hand.
- The interface is displayed through an OpenCV window rather than a separate graphical application.

## 13. Future Improvements

Potential improvements include:

- Add hand gestures for volume control.
- Improve gesture stability using smoothing techniques.
- Support additional audio formats such as WAV and FLAC.
- Develop a dedicated graphical user interface.
- Add playlist management and shuffle functionality.
- Improve gesture classification using machine learning.

## 14. Troubleshooting

### No Songs Detected

- Ensure the `songs` directory exists.
- Check that audio files use the `.mp3` extension.
- Verify that the directory contains supported audio files.

### Webcam Not Working

- Check camera permissions.
- Ensure another application is not using the webcam.
- Verify that the correct camera is available.

### Gestures Not Recognized Properly

- Improve lighting conditions.
- Keep the hand clearly visible.
- Avoid excessive background clutter.
- Position the hand within the camera frame.

### Audio Not Playing

- Verify that Pygame is installed correctly.
- Check whether the audio output device is available.
- Ensure that the MP3 files are valid and accessible.

---

## Conclusion

The Gesture-Controlled Music Player demonstrates how computer vision and hand gesture recognition can be used to create an interactive, touchless music control system. By combining OpenCV, MediaPipe, and Pygame, the project provides a simple way to control local music playback through real-time hand movements.
