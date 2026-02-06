# Additional Muse 2 Sensors Guide

## Available Sensors

The Muse 2 headband includes multiple sensors beyond EEG:

### 1. Accelerometer (ACC)
- **Measures**: Linear acceleration in X, Y, Z axes
- **Units**: g (gravity, where 1g = 9.81 m/s²)
- **Range**: Typically ±2g to ±4g
- **Use Cases**:
  - Head movement detection
  - Tilt/orientation tracking
  - Movement intensity for dynamics
  - Spatial positioning in soundscape

**OSC Address**: `/muse/acc [x, y, z]`

**Example Applications**:
- Head tilt → Filter cutoff frequency
- Forward/back movement → Volume/proximity
- Shake intensity → Distortion/effects amount

### 2. Gyroscope (GYRO)
- **Measures**: Angular velocity (rotation rate)
- **Units**: Degrees per second (°/s)
- **Range**: Typically ±250°/s to ±500°/s
- **Use Cases**:
  - Head rotation detection
  - Panning control
  - Gesture recognition
  - Nodding/shaking detection

**OSC Address**: `/muse/gyro [x, y, z]`

**Axis Mapping**:
- X: Pitch (nodding yes/no)
- Y: Yaw (turning left/right)
- Z: Roll (tilting head side to side)

**Example Applications**:
- Yaw rotation → Stereo panning
- Pitch → Pitch bend in quadrophonic space
- Roll → Spatial rotation around listener
- Quick movements → Trigger effects

### 3. PPG (Photoplethysmogram)
- **Measures**: Blood flow/heart rate
- **Channels**: 3 optical sensors
- **Use Cases**:
  - Heart rate variability (HRV)
  - Pulse detection
  - Relaxation state
  - Rhythm generation

**OSC Address**: `/muse/ppg [ppg1, ppg2, ppg3]`

**Example Applications**:
- Heart rate → Tempo/BPM
- HRV → Texture/randomness
- Pulse peaks → Trigger rhythmic elements
- Average PPG → Ambient intensity

### 4. Battery Status
- **Measures**: Battery percentage
- **Range**: 0-100%
- **Note**: May not be available in all streaming modes

**OSC Address**: `/muse/battery [percentage]`

## Combining Sensors for Spatial Sound

### Quadrophonic Movement Mapping

```
Movement Type          | Sensor   | Spatial Mapping
-----------------------|----------|----------------------------------
Head Turn Left/Right   | GYRO Y   | Pan between L/R speakers
Head Tilt Forward/Back | GYRO X   | Pan between Front/Rear speakers
Head Tilt Side to Side | GYRO Z   | Diagonal panning
Walk/Step Detection    | ACC Z    | Rhythm/pulse trigger
Overall Movement       | ACC Mag  | Global intensity/energy
Mental State           | EEG      | Frequency content per speaker
Heart Rate             | PPG      | Tempo modulation
```

### Example Resonant Frequency Setup

This builds on your previous work with resonant frequencies:

1. **EEG Channels** → Activate specific room modes per speaker
   - TP9 (rear-left) → Low frequency room mode
   - AF7 (front-left) → Mid-low frequency mode
   - AF8 (front-right) → Mid-high frequency mode
   - TP10 (rear-right) → High frequency mode

2. **ACC/GYRO** → Modulate room mode activation
   - Head position changes which modes are active
   - Movement intensity affects amplitude

3. **PPG** → Rhythmic modulation of resonances
   - Pulse creates breathing effect in room modes
   - HRV adds subtle variations

### Max/MSP Example Patch

```
[udpreceive 5005]
|
[route /muse/eeg/all /muse/acc /muse/gyro /muse/ppg]
|         |        |           |
EEG       ACC      GYRO        PPG
|         |        |           |
[unpack  [unpack  [unpack     [unpack
4 floats] 3 floats] 3 floats]  3 floats]
|         |        |           |
|         |        |           [avg] → [scale] → tempo~
|         |        |           |
|         |        [cartopol]→ azimuth for spatialization
|         |        |
|         [expr sqrt($f1*$f1 + $f2*$f2 + $f3*$f3)]
|         |
|         movement magnitude
|
individual speaker gains
```

### Pure Data Example

```
[netreceive -u -b 5005]
|
[oscparse]
|
[route /muse/eeg/all /muse/acc /muse/gyro]
      |              |          |
   [unpack f f f f] [unpack f f f] [unpack f f f]
      |              |          |
   4 speakers    movement    rotation
```

## Creative Applications

### 1. Gestural Sonic Sculpture
- EEG → Base frequency per speaker
- Gyro → Spatial rotation of sound field
- ACC → Intensity/dynamics
- PPG → Pulse/rhythm layer

### 2. Meditative Soundscape
- Alpha waves (EEG) → Harmonic content
- Low movement (ACC/GYRO) → Sustained tones
- Slow heart rate (PPG) → Longer reverb times
- Head orientation → Gentle spatial shifts

### 3. Interactive Performance
- Sharp head movements (GYRO) → Trigger samples
- Walking (ACC) → Tempo changes
- EEG bands → Filter sweeps
- Heart rate increase → Build intensity

### 4. Biofeedback Training
- Target mental state (EEG bands) → Pleasant tones
- Stillness (low ACC/GYRO) → Reward sounds
- Calm heart rate (PPG) → Harmonic richness
- Combined success → Spatial expansion

## Filtering Sensor Data

### Smoothing Noisy Sensors

ACC and GYRO can be noisy. Consider adding smoothing in your audio software:

**Max/MSP**: Use `[slide~]` or `[rampsmooth~]`
**Pure Data**: Use `[lowpass]` or custom smoothing
**SuperCollider**: Use `Lag.kr()` or `LPF`

**Example smoothing times**:
- ACC: 50-100ms for natural movement
- GYRO: 30-50ms for responsive rotation
- PPG: 500-1000ms for heart rate averaging

### Gesture Detection

Use rate of change to detect gestures:

```python
# In your audio software, track delta
previous_gyro_y = 0
current_gyro_y = incoming_value

if abs(current_gyro_y - previous_gyro_y) > threshold:
    # Rapid head turn detected!
    trigger_sound()
```

## Troubleshooting Sensors

### ACC/GYRO Not Available
- Some Muse 2 firmware versions may not stream these
- Try updating Muse firmware via the Muse app
- Check muselsl version: `pip install --upgrade muselsl`

### PPG Values Seem Wrong
- PPG requires good contact with skin behind ears
- Values are raw sensor readings, not heart rate
- You'll need to process the signal to extract HR

### Sensor Data Jittery
- This is normal - sensors are very sensitive
- Apply smoothing/filtering in your audio software
- Increase OSC send rate smoothing window

### Battery Info Not Showing
- Battery data may require specific Muse commands
- Not all streaming modes include battery info
- Check Muse app for actual battery level

## Advanced: Custom Sensor Processing

You can modify the Python script to add custom processing:

### Example: Magnitude Calculation for ACC

```python
def stream_acc_data(self):
    # ... existing code ...
    
    # Calculate magnitude
    magnitude = np.sqrt(sample[0]**2 + sample[1]**2 + sample[2]**2)
    
    # Send magnitude as separate OSC message
    if self.osc_enabled.get() and self.acc_enabled.get() and self.osc_client:
        self.osc_client.send_message("/muse/acc/magnitude", float(magnitude))
```

### Example: Gesture Detection

```python
# Add to __init__:
self.gyro_threshold = tk.DoubleVar(value=100.0)  # deg/s
self.last_gyro_y = 0.0

# In stream_gyro_data():
if abs(sample[1] - self.last_gyro_y) > self.gyro_threshold.get():
    # Rapid turn detected
    self.osc_client.send_message("/muse/gesture/turn", 1.0)
self.last_gyro_y = sample[1]
```

## Recommended Sensor Combinations

**For Immersive Installation**:
- EEG (all 4 channels) → Quadrophonic amplitude
- GYRO Y (yaw) → Pan control
- ACC magnitude → Global energy

**For Performance**:
- EEG alpha/beta ratio → Timbre
- GYRO all axes → 3D spatial control  
- ACC peaks → Percussion triggers
- PPG → Tempo sync

**For Biofeedback**:
- EEG bands → Harmonic content
- ACC (low) → Calmness reward
- PPG → Heart rate monitoring
- GYRO (minimal) → Stillness

---

**Remember**: The magic is in the mapping! Experiment with different combinations to find what works for your artistic vision.
