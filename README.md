# Reswav - Resonant Wave Controller

A real-time visualization and OSC transmission tool for Muse 2 EEG and sensor data, designed for spatial sound and interactive media art applications.

## Features

### Real-Time Data Streaming
- **EEG**: All 4 channels (TP9, AF7, AF8, TP10) with advanced filtering
- **Accelerometer**: 3-axis motion detection (X, Y, Z)
- **Gyroscope**: 3-axis rotation tracking (X, Y, Z)
- **PPG**: 3-channel photoplethysmogram for heart rate monitoring

### Interactive Visualizations
- **Scrolling Line Graphs**: Real-time waveform display for all sensors
- **Toggleable Views**: Show/hide EEG, ACC, GYRO, and PPG graphs independently
- **Color-Coded Channels**: Easy identification of different data streams
- **Single-Page Interface**: All controls and visualizations on one screen

### Signal Processing
- **Multiple Filters**: Bandpass, highpass, lowpass, and notch filters
- **Normalization**: MinMax, Z-score, and robust normalization methods
- **Band Power Extraction**: Extract Delta, Theta, Alpha, Beta, and Gamma bands
- **Real-Time Parameter Adjustment**: Interactive sliders for all settings

### OSC Output
- **Configurable Network**: Set custom IP addresses and ports
- **Individual Channel Control**: Enable/disable specific channels and sensors
- **Bundled Messages**: Efficient transmission of multi-channel data
- **Low Latency**: Optimized for real-time performance

## Installation

### Prerequisites
- Python 3.7 or higher
- Muse 2 headband
- Bluetooth capability

### Install Dependencies

```bash
pip install -r requirements.txt
```

Or individually:
```bash
pip install numpy scipy python-osc pylsl muselsl
```

### Platform-Specific Setup

#### Windows (BlueMuse):
1. Download and install [BlueMuse](https://github.com/kowalej/BlueMuse)
2. Run BlueMuse and connect your Muse 2
3. Click "Start Streaming"

#### Mac/Linux:
```bash
pip install muselsl
muselsl stream
```

## Usage

### 1. Start Muse Streaming

**Windows (BlueMuse):**
- Open BlueMuse
- Connect to Muse 2
- Click "Start Streaming"

**Mac/Linux:**
```bash
muselsl stream
```

### 2. Launch Reswav

```bash
python reswav.py
```

### 3. Connect and Configure

1. Click **"Connect"** button in the top right
2. Configure **OSC Output** section:
   - Set IP address (default: 127.0.0.1)
   - Set port (default: 5005)
   - Click "Apply"
   - Enable "Enable OSC" checkbox

### 4. Adjust Visualization

Toggle graph visibility:
- **EEG**: Brain wave activity
- **ACC**: Head movement/acceleration
- **GYRO**: Head rotation
- **PPG**: Heart rate/blood flow

### 5. Configure Filters

Adjust EEG filtering in real-time:
- **Filter Type**: Choose bandpass, highpass, lowpass, or none
- **Cutoff Frequencies**: Set low and high cutoffs
- **Notch Filter**: Remove 50Hz or 60Hz powerline noise
- **Normalization**: Scale data for your application

## OSC Message Format

### EEG Channels
```
/muse/eeg/TP9  [float]
/muse/eeg/AF7  [float]
/muse/eeg/AF8  [float]
/muse/eeg/TP10 [float]
/muse/eeg/all  [TP9, AF7, AF8, TP10]
```

### Sensors
```
/muse/acc   [x, y, z]      (gravity units)
/muse/gyro  [x, y, z]      (degrees/second)
/muse/ppg   [ppg1, ppg2, ppg3]
```

### Band Power (if enabled)
```
/muse/band/{band_name}/{channel}  [float]
```
Example: `/muse/band/alpha/TP9`

## Quadrophonic Spatial Sound Setup

Map Muse 2 channels to speakers:
```
    AF7 -------- AF8
     🔊          🔊
     |            |
     |    YOU     |
     |            |
     🔊          🔊
    TP9 -------- TP10
```

### Example Mappings

**Brain State → Resonant Frequencies:**
- Extract Alpha band power per channel
- Map to speaker amplitude
- Control room mode activation

**Head Movement → Spatial Position:**
- GYRO Y (yaw) → Left/Right panning
- GYRO X (pitch) → Front/Rear panning
- ACC magnitude → Global intensity

**Heart Rate → Rhythm:**
- PPG data → Tempo modulation
- Pulse peaks → Trigger events

## Interface Overview

### Top Bar
- **RESWAV** branding
- Connection status indicator
- Connect/Disconnect buttons

### Left Panel (Graphs)
- Real-time scrolling visualizations
- Toggle buttons for each sensor group
- Color-coded waveforms
- Auto-scaling displays

### Right Panel (Controls)
- **OSC Output**: Network configuration
- **EEG Filtering**: Signal processing
- **Normalization**: Data scaling
- **Band Power**: Frequency extraction
- **Channel/Sensor Enable**: Output control
- **Activity Log**: Status messages

## Tips for Best Results

### Signal Quality
- Ensure good contact between sensors and skin
- Slightly moisten sensors if needed
- Enable notch filter to remove powerline noise
- Use bandpass filter to focus on frequencies of interest

### Visualization
- Toggle off unused sensor graphs for clarity
- EEG works best with 1-50 Hz bandpass filter
- ACC graphs show movement clearly with ±2g range
- GYRO is sensitive - small head movements visible

### OSC Performance
- Use localhost (127.0.0.1) for same-computer routing
- Disable unused channels to reduce network traffic
- Test with provided test_osc_receiver.py script

### Creative Applications
1. **Meditation Feedback**: Alpha waves → Harmonic resonance
2. **Movement Performance**: GYRO + ACC → Spatial control
3. **Biometric Rhythm**: PPG → Tempo/pulse generation
4. **Neural Soundscape**: All EEG channels → Quadrophonic texture

## Troubleshooting

**"No Muse EEG stream found"**
- Ensure Muse 2 is powered on and paired
- Verify BlueMuse or muselsl is running
- Check Bluetooth connection

**Graphs not updating**
- Click "Connect" button
- Check activity log for errors
- Restart Muse streaming software

**OSC not received**
- Verify IP and port settings
- Test with test_osc_receiver.py
- Check firewall settings

**Noisy signals**
- Enable notch filter (50/60 Hz)
- Improve sensor contact
- Use robust normalization

## Keyboard Shortcuts

- **Scroll**: Mouse wheel or trackpad in main window
- **Toggle Graphs**: Click checkbox buttons at top of graph area

## System Requirements

- **OS**: Windows 10+, macOS 10.14+, Linux (Ubuntu 20.04+)
- **Python**: 3.7 or higher
- **RAM**: 2GB minimum, 4GB recommended
- **Display**: 1400x1000 minimum resolution recommended

## Credits

Created for interactive media art and spatial sound research with Muse 2 EEG headband.

## License

This software is provided as-is for research and artistic purposes.

---

**Reswav** - Making brain waves visible and audible. 🧠🌊🔊
