# Quick Start Guide - Muse 2 EEG to OSC Controller

## 5-Minute Setup

### 1. Install Dependencies (2 minutes)
```bash
pip install -r requirements.txt
```

### 2. Start Muse Stream (1 minute)

**Windows (BlueMuse):**
- Open BlueMuse app
- Click your Muse 2 device
- Click "Start Streaming"

**Mac/Linux:**
```bash
muselsl stream
```

### 3. Run the Controller (30 seconds)
```bash
python muse_osc_controller.py
```

### 4. Connect & Configure (1 minute)

1. Click **"Connect to Muse"** button
2. Go to **"OSC Output"** tab
3. Set IP: `127.0.0.1` (localhost)
4. Set Port: `5005`
5. Click **"Apply OSC Settings"**
6. Enable **"Enable OSC Output"** checkbox

### 5. Test Reception (30 seconds)

In a new terminal:
```bash
python test_osc_receiver.py
```

You should see EEG data streaming!

## Common Settings for Spatial Sound

### For Resonant Frequency Activation:

**Filtering Tab:**
- Filter Type: **Bandpass**
- Low Cutoff: **8 Hz**
- High Cutoff: **13 Hz** (Alpha band)
- Notch Filter: **Enabled** (50 or 60 Hz)
- Normalization: **MinMax** (0.0 to 1.0)

**Or use Band Extraction:**
- Enable **"Extract Band Power"**
- Select Band: **Alpha**
- This gives you cleaner power values for amplitude control

### For Full Spectrum Spatial Panning:

**Filtering Tab:**
- Filter Type: **Bandpass**
- Low Cutoff: **1 Hz**
- High Cutoff: **50 Hz**
- Notch Filter: **Enabled**
- Normalization: **MinMax** (-1.0 to 1.0) for bipolar control

### For Meditation/Focus Monitoring:

**Filtering Tab:**
- Filter Type: **Bandpass**
- Low Cutoff: **1 Hz**
- High Cutoff: **30 Hz**
- Enable **Band Extraction**
- Test different bands (Theta for meditation, Beta for focus)

## Quadrophonic Speaker Mapping

```
    AF7 -------- AF8
     🔊          🔊
     |            |
     |    YOU     |
     |            |
     🔊          🔊
    TP9 -------- TP10
```

In your audio software (Max/MSP, Pure Data, etc.):
- Route `/muse/eeg/TP9` → Rear Left Speaker
- Route `/muse/eeg/AF7` → Front Left Speaker
- Route `/muse/eeg/AF8` → Front Right Speaker
- Route `/muse/eeg/TP10` → Rear Right Speaker

## Troubleshooting in 30 Seconds

**"No stream found":**
- Is Muse 2 powered on? (LED should be on)
- Is BlueMuse/muselsl running?
- Try: Restart Muse 2 and streaming software

**"No OSC data":**
- Run test_osc_receiver.py to verify
- Check IP and port match in both applications
- Enable "Enable OSC Output" checkbox

**"Noisy signal":**
- Moisten sensors slightly
- Ensure good contact with skin
- Enable notch filter (50/60 Hz)
- Use robust normalization

## Next Steps

- Read full README.md for advanced features
- Experiment with different filter settings
- Try different frequency bands
- Map to your sound synthesis parameters

## Example Max/MSP Patch (Pseudocode)

```
[udpreceive 5005]
|
[route /muse/eeg/TP9 /muse/eeg/AF7 /muse/eeg/AF8 /muse/eeg/TP10]
|    |    |    |
|    |    |    [scale 0. 1. 0. 1.] → [*~ ] → [dac~ 4] (Rear Right)
|    |    [scale 0. 1. 0. 1.] → [*~ ] → [dac~ 3] (Front Right)
|    [scale 0. 1. 0. 1.] → [*~ ] → [dac~ 2] (Front Left)
[scale 0. 1. 0. 1.] → [*~ ] → [dac~ 1] (Rear Left)
```

---

**Have fun creating brain-controlled spatial soundscapes! 🎵🧠**
