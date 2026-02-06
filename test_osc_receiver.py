#!/usr/bin/env python3
"""
Simple OSC Receiver for Testing Muse 2 EEG Data
Prints incoming OSC messages to console
"""

from pythonosc import dispatcher
from pythonosc import osc_server
import argparse

def handle_eeg_channel(address, *args):
    """Handle individual channel messages"""
    channel = address.split('/')[-1]
    value = args[0] if args else 0.0
    print(f"Channel {channel:4s}: {value:7.4f}")

def handle_eeg_all(address, *args):
    """Handle bundled message with all channels"""
    print(f"\n[EEG] All Channels: TP9={args[0]:.4f} AF7={args[1]:.4f} AF8={args[2]:.4f} TP10={args[3]:.4f}")

def handle_acc(address, *args):
    """Handle accelerometer data"""
    print(f"[ACC] X={args[0]:.3f}g Y={args[1]:.3f}g Z={args[2]:.3f}g")

def handle_gyro(address, *args):
    """Handle gyroscope data"""
    print(f"[GYRO] X={args[0]:.2f}°/s Y={args[1]:.2f}°/s Z={args[2]:.2f}°/s")

def handle_ppg(address, *args):
    """Handle PPG data"""
    print(f"[PPG] CH1={args[0]:.1f} CH2={args[1]:.1f} CH3={args[2]:.1f}")

def handle_battery(address, *args):
    """Handle battery status"""
    print(f"[BATTERY] Level: {args[0]:.0f}%")

def handle_band_power(address, *args):
    """Handle frequency band power messages"""
    parts = address.split('/')
    band = parts[-2]
    channel = parts[-1]
    power = args[0] if args else 0.0
    print(f"Band Power [{band:5s}] {channel:4s}: {power:.6f}")

def handle_fallback(address, *args):
    """Handle any other messages"""
    print(f"Unknown: {address} -> {args}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="OSC Receiver for Muse 2 EEG Data")
    parser.add_argument("--ip", default="127.0.0.1", help="IP address to listen on")
    parser.add_argument("--port", type=int, default=5005, help="Port to listen on")
    args = parser.parse_args()
    
    # Create dispatcher
    disp = dispatcher.Dispatcher()
    
    # Map OSC addresses to handlers
    disp.map("/muse/eeg/TP9", handle_eeg_channel)
    disp.map("/muse/eeg/AF7", handle_eeg_channel)
    disp.map("/muse/eeg/AF8", handle_eeg_channel)
    disp.map("/muse/eeg/TP10", handle_eeg_channel)
    disp.map("/muse/eeg/all", handle_eeg_all)
    disp.map("/muse/acc", handle_acc)
    disp.map("/muse/gyro", handle_gyro)
    disp.map("/muse/ppg", handle_ppg)
    disp.map("/muse/battery", handle_battery)
    disp.map("/muse/band/*/*", handle_band_power)
    disp.set_default_handler(handle_fallback)
    
    # Create and start server
    server = osc_server.ThreadingOSCUDPServer((args.ip, args.port), disp)
    print(f"OSC Receiver listening on {args.ip}:{args.port}")
    print("Waiting for Muse 2 EEG data...\n")
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.shutdown()
