#!/usr/bin/env python3
"""
Reswav - Resonant Wave EEG & Sensor Controller
Real-time visualization and OSC transmission for Muse 2 data
For spatial sound and interactive media art applications
"""

import tkinter as tk
from tkinter import ttk, scrolledtext
import numpy as np
from scipy import signal
from collections import deque
import threading
import time
from datetime import datetime
from pythonosc import udp_client
from pylsl import StreamInlet, resolve_byprop
import json

class EEGFilter:
    """Signal processing and filtering for EEG data"""
    
    def __init__(self, sample_rate=256):
        self.sample_rate = sample_rate
        self.history_length = int(sample_rate * 2)  # 2 seconds of history
        self.channel_history = {
            'TP9': deque(maxlen=self.history_length),
            'AF7': deque(maxlen=self.history_length),
            'AF8': deque(maxlen=self.history_length),
            'TP10': deque(maxlen=self.history_length)
        }
        
    def apply_bandpass(self, data, lowcut, highcut):
        """Apply bandpass filter"""
        nyquist = self.sample_rate / 2
        low = lowcut / nyquist
        high = highcut / nyquist
        
        if low <= 0 or high >= 1:
            return data
            
        b, a = signal.butter(4, [low, high], btype='band')
        return signal.filtfilt(b, a, data)
    
    def apply_notch(self, data, freq=50.0, quality=30.0):
        """Apply notch filter (for powerline noise)"""
        nyquist = self.sample_rate / 2
        w0 = freq / nyquist
        
        if w0 <= 0 or w0 >= 1:
            return data
            
        b, a = signal.iirnotch(w0, quality)
        return signal.filtfilt(b, a, data)
    
    def apply_highpass(self, data, cutoff):
        """Apply highpass filter"""
        nyquist = self.sample_rate / 2
        normal_cutoff = cutoff / nyquist
        
        if normal_cutoff <= 0 or normal_cutoff >= 1:
            return data
            
        b, a = signal.butter(4, normal_cutoff, btype='high')
        return signal.filtfilt(b, a, data)
    
    def apply_lowpass(self, data, cutoff):
        """Apply lowpass filter"""
        nyquist = self.sample_rate / 2
        normal_cutoff = cutoff / nyquist
        
        if normal_cutoff <= 0 or normal_cutoff >= 1:
            return data
            
        b, a = signal.butter(4, normal_cutoff, btype='low')
        return signal.filtfilt(b, a, data)
    
    def normalize_data(self, data, method='minmax', min_val=0.0, max_val=1.0):
        """Normalize data using various methods"""
        if len(data) == 0:
            return data
            
        if method == 'minmax':
            data_min = np.min(data)
            data_max = np.max(data)
            if data_max - data_min == 0:
                return np.full_like(data, (min_val + max_val) / 2)
            normalized = (data - data_min) / (data_max - data_min)
            return normalized * (max_val - min_val) + min_val
            
        elif method == 'zscore':
            mean = np.mean(data)
            std = np.std(data)
            if std == 0:
                return np.zeros_like(data)
            return (data - mean) / std
            
        elif method == 'robust':
            median = np.median(data)
            mad = np.median(np.abs(data - median))
            if mad == 0:
                return np.zeros_like(data)
            return (data - median) / mad
            
        return data
    
    def extract_band_power(self, data, band_range):
        """Extract power in specific frequency band"""
        if len(data) < 64:  # Need minimum samples
            return 0.0
            
        freqs, psd = signal.welch(data, self.sample_rate, nperseg=min(256, len(data)))
        idx_band = np.logical_and(freqs >= band_range[0], freqs <= band_range[1])
        return np.sum(psd[idx_band])


class ScrollingGraph(tk.Canvas):
    """Scrolling line graph widget for real-time data visualization"""
    
    def __init__(self, parent, width=600, height=100, color='#00ff00', label='', **kwargs):
        super().__init__(parent, width=width, height=height, bg='#1a1a1a', 
                        highlightthickness=1, highlightbackground='#444444', **kwargs)
        
        self.width = width
        self.height = height
        self.color = color
        self.label = label
        self.data = deque(maxlen=width)
        self.min_val = -1.0
        self.max_val = 1.0
        
        # Initialize with zeros
        for _ in range(width):
            self.data.append(0.0)
        
        # Draw label
        self.create_text(10, 10, text=label, fill='white', anchor='nw', font=('Arial', 9, 'bold'))
        
    def add_point(self, value):
        """Add a new data point"""
        self.data.append(value)
        self.redraw()
    
    def set_range(self, min_val, max_val):
        """Set the Y-axis range"""
        self.min_val = min_val
        self.max_val = max_val
    
    def redraw(self):
        """Redraw the graph"""
        self.delete('line')
        
        if len(self.data) < 2:
            return
        
        # Draw grid lines
        self.delete('grid')
        for i in range(5):
            y = i * self.height / 4
            self.create_line(0, y, self.width, y, fill='#333333', tags='grid')
        
        # Draw center line
        center_y = self.height / 2
        self.create_line(0, center_y, self.width, center_y, fill='#555555', tags='grid')
        
        # Calculate points
        points = []
        data_range = self.max_val - self.min_val
        if data_range == 0:
            data_range = 1.0
        
        for i, value in enumerate(self.data):
            x = i
            # Invert Y so higher values are at top
            y = self.height - ((value - self.min_val) / data_range * self.height)
            y = max(0, min(self.height, y))  # Clamp to canvas
            points.extend([x, y])
        
        # Draw line
        if len(points) >= 4:
            self.create_line(points, fill=self.color, width=2, tags='line', smooth=True)


class Reswav:
    """Main application class for Reswav"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("Reswav - Resonant Wave Controller")
        self.root.geometry("1400x1000")
        self.root.configure(bg='#2b2b2b')
        
        # Initialize variables
        self.eeg_inlet = None
        self.acc_inlet = None
        self.gyro_inlet = None
        self.ppg_inlet = None
        self.streaming = False
        self.osc_client = None
        self.eeg_filter = EEGFilter()
        
        # Channel names for Muse 2
        self.channels = ['TP9', 'AF7', 'AF8', 'TP10']
        self.channel_data = {ch: 0.0 for ch in self.channels}
        self.channel_enabled = {ch: tk.BooleanVar(value=True) for ch in self.channels}
        
        # Additional sensor data
        self.acc_data = {'x': 0.0, 'y': 0.0, 'z': 0.0}
        self.gyro_data = {'x': 0.0, 'y': 0.0, 'z': 0.0}
        self.ppg_data = {'ppg1': 0.0, 'ppg2': 0.0, 'ppg3': 0.0}
        self.battery_level = 0
        
        # Sensor enable flags
        self.acc_enabled = tk.BooleanVar(value=True)
        self.gyro_enabled = tk.BooleanVar(value=True)
        self.ppg_enabled = tk.BooleanVar(value=True)
        
        # OSC settings
        self.osc_ip = tk.StringVar(value="127.0.0.1")
        self.osc_port = tk.IntVar(value=5005)
        self.osc_enabled = tk.BooleanVar(value=False)
        
        # Filter settings
        self.filter_type = tk.StringVar(value="bandpass")
        self.bandpass_low = tk.DoubleVar(value=1.0)
        self.bandpass_high = tk.DoubleVar(value=50.0)
        self.notch_freq = tk.DoubleVar(value=50.0)
        self.notch_enabled = tk.BooleanVar(value=True)
        
        # Normalization settings
        self.norm_method = tk.StringVar(value="minmax")
        self.norm_min = tk.DoubleVar(value=0.0)
        self.norm_max = tk.DoubleVar(value=1.0)
        
        # Frequency band extraction
        self.band_extraction = tk.BooleanVar(value=False)
        self.selected_band = tk.StringVar(value="alpha")
        
        # Frequency bands
        self.freq_bands = {
            'delta': (0.5, 4),
            'theta': (4, 8),
            'alpha': (8, 13),
            'beta': (13, 30),
            'gamma': (30, 50)
        }
        
        # Graph visibility toggles
        self.show_eeg_graphs = tk.BooleanVar(value=True)
        self.show_acc_graphs = tk.BooleanVar(value=False)
        self.show_gyro_graphs = tk.BooleanVar(value=False)
        self.show_ppg_graphs = tk.BooleanVar(value=False)
        
        # Build GUI
        self.create_gui()
        
        # Start update loop
        self.update_display()
        
    def create_gui(self):
        """Create the single-page GUI layout"""
        
        # Create main container with scrollbar
        main_canvas = tk.Canvas(self.root, bg='#2b2b2b', highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.root, orient="vertical", command=main_canvas.yview)
        scrollable_frame = ttk.Frame(main_canvas)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: main_canvas.configure(scrollregion=main_canvas.bbox("all"))
        )
        
        main_canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        main_canvas.configure(yscrollcommand=scrollbar.set)
        
        # ===== HEADER / CONNECTION =====
        header_frame = tk.Frame(scrollable_frame, bg='#1a1a1a', pady=10)
        header_frame.pack(fill='x', padx=10, pady=5)
        
        title_label = tk.Label(header_frame, text="RESWAV", font=('Arial', 24, 'bold'), 
                               fg='#00ff88', bg='#1a1a1a')
        title_label.pack(side='left', padx=20)
        
        subtitle_label = tk.Label(header_frame, text="Resonant Wave Controller", 
                                 font=('Arial', 10), fg='#888888', bg='#1a1a1a')
        subtitle_label.pack(side='left', padx=5)
        
        # Connection controls
        conn_frame = tk.Frame(header_frame, bg='#1a1a1a')
        conn_frame.pack(side='right', padx=20)
        
        self.status_label = tk.Label(conn_frame, text="● Disconnected", 
                                     font=('Arial', 10, 'bold'), fg="#ff4444", bg='#1a1a1a')
        self.status_label.pack(side='left', padx=10)
        
        self.connect_btn = tk.Button(conn_frame, text="Connect", command=self.connect_muse,
                                     bg='#00aa66', fg='white', font=('Arial', 10, 'bold'),
                                     padx=20, pady=5, relief='flat', cursor='hand2')
        self.connect_btn.pack(side='left', padx=5)
        
        self.disconnect_btn = tk.Button(conn_frame, text="Disconnect", command=self.disconnect_muse,
                                       bg='#aa3333', fg='white', font=('Arial', 10, 'bold'),
                                       padx=20, pady=5, relief='flat', state='disabled', cursor='hand2')
        self.disconnect_btn.pack(side='left', padx=5)
        
        # ===== MAIN CONTENT AREA =====
        content_frame = tk.Frame(scrollable_frame, bg='#2b2b2b')
        content_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Left column - Graphs
        left_column = tk.Frame(content_frame, bg='#2b2b2b')
        left_column.pack(side='left', fill='both', expand=True, padx=(0, 5))
        
        # Right column - Controls
        right_column = tk.Frame(content_frame, bg='#2b2b2b', width=400)
        right_column.pack(side='right', fill='y', padx=(5, 0))
        right_column.pack_propagate(False)
        
        # ===== LEFT COLUMN - GRAPHS =====
        self.create_graphs_section(left_column)
        
        # ===== RIGHT COLUMN - CONTROLS =====
        self.create_controls_section(right_column)
        
        # Pack scrollbar and canvas
        main_canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
    def create_graphs_section(self, parent):
        """Create the graphs section"""
        
        # Graph control header
        graph_header = tk.Frame(parent, bg='#1a1a1a', pady=10)
        graph_header.pack(fill='x', padx=5, pady=5)
        
        tk.Label(graph_header, text="Real-Time Visualizations", font=('Arial', 14, 'bold'),
                fg='#00ff88', bg='#1a1a1a').pack(side='left', padx=10)
        
        # Toggle buttons
        toggle_frame = tk.Frame(graph_header, bg='#1a1a1a')
        toggle_frame.pack(side='right', padx=10)
        
        tk.Checkbutton(toggle_frame, text="EEG", variable=self.show_eeg_graphs,
                      bg='#1a1a1a', fg='white', selectcolor='#333333',
                      activebackground='#1a1a1a', activeforeground='#00ff88',
                      font=('Arial', 9, 'bold')).pack(side='left', padx=5)
        
        tk.Checkbutton(toggle_frame, text="ACC", variable=self.show_acc_graphs,
                      bg='#1a1a1a', fg='white', selectcolor='#333333',
                      activebackground='#1a1a1a', activeforeground='#00ff88',
                      font=('Arial', 9, 'bold')).pack(side='left', padx=5)
        
        tk.Checkbutton(toggle_frame, text="GYRO", variable=self.show_gyro_graphs,
                      bg='#1a1a1a', fg='white', selectcolor='#333333',
                      activebackground='#1a1a1a', activeforeground='#00ff88',
                      font=('Arial', 9, 'bold')).pack(side='left', padx=5)
        
        tk.Checkbutton(toggle_frame, text="PPG", variable=self.show_ppg_graphs,
                      bg='#1a1a1a', fg='white', selectcolor='#333333',
                      activebackground='#1a1a1a', activeforeground='#00ff88',
                      font=('Arial', 9, 'bold')).pack(side='left', padx=5)
        
        # Graphs container
        graphs_container = tk.Frame(parent, bg='#2b2b2b')
        graphs_container.pack(fill='both', expand=True, padx=5, pady=5)
        
        # EEG Graphs
        self.eeg_graph_frame = tk.Frame(graphs_container, bg='#2b2b2b')
        self.eeg_graph_frame.pack(fill='x', pady=5)
        
        self.eeg_graphs = {}
        eeg_colors = {'TP9': '#ff4444', 'AF7': '#44ff44', 'AF8': '#4444ff', 'TP10': '#ffff44'}
        
        for channel in self.channels:
            graph = ScrollingGraph(self.eeg_graph_frame, width=700, height=80, 
                                  color=eeg_colors[channel], label=f'EEG - {channel}')
            graph.pack(pady=2)
            graph.set_range(-100, 100)
            self.eeg_graphs[channel] = graph
        
        # ACC Graphs
        self.acc_graph_frame = tk.Frame(graphs_container, bg='#2b2b2b')
        self.acc_graph_frame.pack(fill='x', pady=5)
        
        self.acc_graphs = {}
        acc_colors = {'x': '#ff6666', 'y': '#66ff66', 'z': '#6666ff'}
        
        for axis in ['x', 'y', 'z']:
            graph = ScrollingGraph(self.acc_graph_frame, width=700, height=80,
                                  color=acc_colors[axis], label=f'ACC - {axis.upper()}')
            graph.pack(pady=2)
            graph.set_range(-2, 2)
            self.acc_graphs[axis] = graph
        
        # GYRO Graphs
        self.gyro_graph_frame = tk.Frame(graphs_container, bg='#2b2b2b')
        self.gyro_graph_frame.pack(fill='x', pady=5)
        
        self.gyro_graphs = {}
        gyro_colors = {'x': '#ff8844', 'y': '#88ff44', 'z': '#4488ff'}
        
        for axis in ['x', 'y', 'z']:
            graph = ScrollingGraph(self.gyro_graph_frame, width=700, height=80,
                                  color=gyro_colors[axis], label=f'GYRO - {axis.upper()}')
            graph.pack(pady=2)
            graph.set_range(-500, 500)
            self.gyro_graphs[axis] = graph
        
        # PPG Graphs
        self.ppg_graph_frame = tk.Frame(graphs_container, bg='#2b2b2b')
        self.ppg_graph_frame.pack(fill='x', pady=5)
        
        self.ppg_graphs = {}
        ppg_colors = {'ppg1': '#ff44ff', 'ppg2': '#44ffff', 'ppg3': '#ffff44'}
        
        for channel in ['ppg1', 'ppg2', 'ppg3']:
            graph = ScrollingGraph(self.ppg_graph_frame, width=700, height=80,
                                  color=ppg_colors[channel], label=f'PPG - {channel.upper()}')
            graph.pack(pady=2)
            graph.set_range(0, 5000)
            self.ppg_graphs[channel] = graph
        
        # Initially hide non-EEG graphs
        self.acc_graph_frame.pack_forget()
        self.gyro_graph_frame.pack_forget()
        self.ppg_graph_frame.pack_forget()
        
    def create_controls_section(self, parent):
        """Create the controls section"""
        
        # OSC Settings
        osc_frame = self.create_section_frame(parent, "OSC Output")
        
        tk.Label(osc_frame, text="IP Address:", bg='#1a1a1a', fg='white').grid(row=0, column=0, sticky='w', padx=5, pady=3)
        tk.Entry(osc_frame, textvariable=self.osc_ip, width=15, bg='#333333', fg='white',
                insertbackground='white').grid(row=0, column=1, sticky='ew', padx=5, pady=3)
        
        tk.Label(osc_frame, text="Port:", bg='#1a1a1a', fg='white').grid(row=1, column=0, sticky='w', padx=5, pady=3)
        tk.Entry(osc_frame, textvariable=self.osc_port, width=15, bg='#333333', fg='white',
                insertbackground='white').grid(row=1, column=1, sticky='ew', padx=5, pady=3)
        
        tk.Button(osc_frame, text="Apply", command=self.apply_osc_settings,
                 bg='#0066aa', fg='white', relief='flat', cursor='hand2').grid(row=2, column=0, columnspan=2, pady=5)
        
        tk.Checkbutton(osc_frame, text="Enable OSC", variable=self.osc_enabled,
                      bg='#1a1a1a', fg='white', selectcolor='#333333',
                      activebackground='#1a1a1a', font=('Arial', 9, 'bold')).grid(row=3, column=0, columnspan=2, pady=3)
        
        self.osc_status = tk.Label(osc_frame, text="OSC: Disabled", fg='gray', bg='#1a1a1a',
                                  font=('Arial', 8))
        self.osc_status.grid(row=4, column=0, columnspan=2, pady=3)
        
        osc_frame.columnconfigure(1, weight=1)
        
        # Filter Settings
        filter_frame = self.create_section_frame(parent, "EEG Filtering")
        
        tk.Label(filter_frame, text="Type:", bg='#1a1a1a', fg='white').grid(row=0, column=0, sticky='w', padx=5, pady=3)
        filter_combo = ttk.Combobox(filter_frame, textvariable=self.filter_type,
                                    values=['bandpass', 'highpass', 'lowpass', 'none'],
                                    width=12, state='readonly')
        filter_combo.grid(row=0, column=1, sticky='ew', padx=5, pady=3)
        
        tk.Label(filter_frame, text="Low Cut (Hz):", bg='#1a1a1a', fg='white').grid(row=1, column=0, sticky='w', padx=5, pady=3)
        low_scale = tk.Scale(filter_frame, from_=0.1, to=30, resolution=0.1,
                            variable=self.bandpass_low, orient='horizontal',
                            bg='#1a1a1a', fg='white', highlightthickness=0, troughcolor='#333333')
        low_scale.grid(row=1, column=1, sticky='ew', padx=5, pady=3)
        
        tk.Label(filter_frame, text="High Cut (Hz):", bg='#1a1a1a', fg='white').grid(row=2, column=0, sticky='w', padx=5, pady=3)
        high_scale = tk.Scale(filter_frame, from_=1, to=100, resolution=0.1,
                             variable=self.bandpass_high, orient='horizontal',
                             bg='#1a1a1a', fg='white', highlightthickness=0, troughcolor='#333333')
        high_scale.grid(row=2, column=1, sticky='ew', padx=5, pady=3)
        
        tk.Checkbutton(filter_frame, text="Notch Filter", variable=self.notch_enabled,
                      bg='#1a1a1a', fg='white', selectcolor='#333333',
                      activebackground='#1a1a1a').grid(row=3, column=0, sticky='w', padx=5, pady=3)
        
        notch_combo = ttk.Combobox(filter_frame, textvariable=self.notch_freq,
                                   values=[50.0, 60.0], width=12, state='readonly')
        notch_combo.grid(row=3, column=1, sticky='ew', padx=5, pady=3)
        
        filter_frame.columnconfigure(1, weight=1)
        
        # Normalization
        norm_frame = self.create_section_frame(parent, "Normalization")
        
        tk.Label(norm_frame, text="Method:", bg='#1a1a1a', fg='white').grid(row=0, column=0, sticky='w', padx=5, pady=3)
        norm_combo = ttk.Combobox(norm_frame, textvariable=self.norm_method,
                                  values=['minmax', 'zscore', 'robust'],
                                  width=12, state='readonly')
        norm_combo.grid(row=0, column=1, sticky='ew', padx=5, pady=3)
        
        tk.Label(norm_frame, text="Min:", bg='#1a1a1a', fg='white').grid(row=1, column=0, sticky='w', padx=5, pady=3)
        min_scale = tk.Scale(norm_frame, from_=-1, to=1, resolution=0.1,
                            variable=self.norm_min, orient='horizontal',
                            bg='#1a1a1a', fg='white', highlightthickness=0, troughcolor='#333333')
        min_scale.grid(row=1, column=1, sticky='ew', padx=5, pady=3)
        
        tk.Label(norm_frame, text="Max:", bg='#1a1a1a', fg='white').grid(row=2, column=0, sticky='w', padx=5, pady=3)
        max_scale = tk.Scale(norm_frame, from_=0, to=2, resolution=0.1,
                            variable=self.norm_max, orient='horizontal',
                            bg='#1a1a1a', fg='white', highlightthickness=0, troughcolor='#333333')
        max_scale.grid(row=2, column=1, sticky='ew', padx=5, pady=3)
        
        norm_frame.columnconfigure(1, weight=1)
        
        # Band Extraction
        band_frame = self.create_section_frame(parent, "Band Power")
        
        tk.Checkbutton(band_frame, text="Extract Band", variable=self.band_extraction,
                      bg='#1a1a1a', fg='white', selectcolor='#333333',
                      activebackground='#1a1a1a').grid(row=0, column=0, sticky='w', padx=5, pady=3)
        
        band_combo = ttk.Combobox(band_frame, textvariable=self.selected_band,
                                  values=['delta', 'theta', 'alpha', 'beta', 'gamma'],
                                  width=12, state='readonly')
        band_combo.grid(row=0, column=1, sticky='ew', padx=5, pady=3)
        
        band_frame.columnconfigure(1, weight=1)
        
        # Channel Enable
        channel_frame = self.create_section_frame(parent, "EEG Channels")
        
        for idx, ch in enumerate(self.channels):
            tk.Checkbutton(channel_frame, text=ch, variable=self.channel_enabled[ch],
                          bg='#1a1a1a', fg='white', selectcolor='#333333',
                          activebackground='#1a1a1a').grid(row=idx//2, column=idx%2, sticky='w', padx=10, pady=2)
        
        # Sensor Enable
        sensor_frame = self.create_section_frame(parent, "Sensors")
        
        tk.Checkbutton(sensor_frame, text="Accelerometer", variable=self.acc_enabled,
                      bg='#1a1a1a', fg='white', selectcolor='#333333',
                      activebackground='#1a1a1a').grid(row=0, column=0, sticky='w', padx=5, pady=2)
        
        tk.Checkbutton(sensor_frame, text="Gyroscope", variable=self.gyro_enabled,
                      bg='#1a1a1a', fg='white', selectcolor='#333333',
                      activebackground='#1a1a1a').grid(row=1, column=0, sticky='w', padx=5, pady=2)
        
        tk.Checkbutton(sensor_frame, text="PPG", variable=self.ppg_enabled,
                      bg='#1a1a1a', fg='white', selectcolor='#333333',
                      activebackground='#1a1a1a').grid(row=2, column=0, sticky='w', padx=5, pady=2)
        
        # Log
        log_frame = self.create_section_frame(parent, "Activity Log")
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=8, width=40,
                                                  bg='#0a0a0a', fg='#00ff88',
                                                  insertbackground='white',
                                                  font=('Courier', 8))
        self.log_text.pack(fill='both', expand=True, padx=5, pady=5)
        
    def create_section_frame(self, parent, title):
        """Create a styled section frame"""
        frame = tk.LabelFrame(parent, text=title, bg='#1a1a1a', fg='#00ff88',
                             font=('Arial', 10, 'bold'), padx=10, pady=10)
        frame.pack(fill='x', padx=5, pady=5)
        return frame
        
    def log_message(self, message):
        """Add message to log"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert('end', f"[{timestamp}] {message}\n")
        self.log_text.see('end')
        
    def connect_muse(self):
        """Connect to Muse device via LSL"""
        self.log_message("Searching for Muse streams...")
        
        try:
            # Look for EEG stream
            eeg_streams = resolve_byprop('type', 'EEG', timeout=5)
            
            if not eeg_streams:
                self.log_message("ERROR: No Muse EEG stream found!")
                self.log_message("Please ensure muselsl is streaming")
                return
            
            # Connect to EEG stream
            self.eeg_inlet = StreamInlet(eeg_streams[0])
            self.log_message(f"✓ Connected to EEG")
            
            # Look for ACC stream
            try:
                acc_streams = resolve_byprop('type', 'ACC', timeout=2)
                if acc_streams:
                    self.acc_inlet = StreamInlet(acc_streams[0])
                    self.log_message(f"✓ Connected to ACC")
            except:
                self.log_message("⚠ ACC not available")
            
            # Look for GYRO stream
            try:
                gyro_streams = resolve_byprop('type', 'GYRO', timeout=2)
                if gyro_streams:
                    self.gyro_inlet = StreamInlet(gyro_streams[0])
                    self.log_message(f"✓ Connected to GYRO")
            except:
                self.log_message("⚠ GYRO not available")
            
            # Look for PPG stream
            try:
                ppg_streams = resolve_byprop('type', 'PPG', timeout=2)
                if ppg_streams:
                    self.ppg_inlet = StreamInlet(ppg_streams[0])
                    self.log_message(f"✓ Connected to PPG")
            except:
                self.log_message("⚠ PPG not available")
            
            # Start streaming threads
            self.streaming = True
            
            # EEG stream thread
            self.eeg_thread = threading.Thread(target=self.stream_eeg_data, daemon=True)
            self.eeg_thread.start()
            
            # Additional sensor threads
            if self.acc_inlet:
                self.acc_thread = threading.Thread(target=self.stream_acc_data, daemon=True)
                self.acc_thread.start()
            
            if self.gyro_inlet:
                self.gyro_thread = threading.Thread(target=self.stream_gyro_data, daemon=True)
                self.gyro_thread.start()
            
            if self.ppg_inlet:
                self.ppg_thread = threading.Thread(target=self.stream_ppg_data, daemon=True)
                self.ppg_thread.start()
            
            # Update UI
            self.status_label.config(text="● Connected", fg="#44ff44")
            self.connect_btn.config(state='disabled')
            self.disconnect_btn.config(state='normal')
            
            self.log_message("Streaming started!")
            
        except Exception as e:
            self.log_message(f"ERROR: {str(e)}")
            
    def disconnect_muse(self):
        """Disconnect from Muse"""
        self.streaming = False
        
        if self.eeg_inlet:
            self.eeg_inlet.close()
            self.eeg_inlet = None
        
        if self.acc_inlet:
            self.acc_inlet.close()
            self.acc_inlet = None
            
        if self.gyro_inlet:
            self.gyro_inlet.close()
            self.gyro_inlet = None
            
        if self.ppg_inlet:
            self.ppg_inlet.close()
            self.ppg_inlet = None
        
        self.status_label.config(text="● Disconnected", fg="#ff4444")
        self.connect_btn.config(state='normal')
        self.disconnect_btn.config(state='disabled')
        
        self.log_message("Disconnected from Muse")
        
    def stream_eeg_data(self):
        """Stream and process EEG data"""
        while self.streaming and self.eeg_inlet:
            try:
                sample, timestamp = self.eeg_inlet.pull_sample(timeout=1.0)
                
                if sample is None:
                    continue
                
                for idx, channel in enumerate(self.channels):
                    if idx < len(sample):
                        raw_value = sample[idx]
                        
                        self.eeg_filter.channel_history[channel].append(raw_value)
                        
                        if len(self.eeg_filter.channel_history[channel]) > 64:
                            filtered_data = np.array(self.eeg_filter.channel_history[channel])
                            
                            if self.notch_enabled.get():
                                filtered_data = self.eeg_filter.apply_notch(
                                    filtered_data, 
                                    self.notch_freq.get()
                                )
                            
                            filter_type = self.filter_type.get()
                            if filter_type == 'bandpass':
                                filtered_data = self.eeg_filter.apply_bandpass(
                                    filtered_data,
                                    self.bandpass_low.get(),
                                    self.bandpass_high.get()
                                )
                            elif filter_type == 'highpass':
                                filtered_data = self.eeg_filter.apply_highpass(
                                    filtered_data,
                                    self.bandpass_low.get()
                                )
                            elif filter_type == 'lowpass':
                                filtered_data = self.eeg_filter.apply_lowpass(
                                    filtered_data,
                                    self.bandpass_high.get()
                                )
                            
                            if self.band_extraction.get():
                                band = self.selected_band.get()
                                band_range = self.freq_bands[band]
                                power = self.eeg_filter.extract_band_power(filtered_data, band_range)
                                
                                if self.osc_enabled.get() and self.osc_client:
                                    self.osc_client.send_message(f"/muse/band/{band}/{channel}", power)
                            
                            normalized = self.eeg_filter.normalize_data(
                                filtered_data,
                                self.norm_method.get(),
                                self.norm_min.get(),
                                self.norm_max.get()
                            )
                            
                            processed_value = normalized[-1]
                            
                        else:
                            processed_value = raw_value
                        
                        self.channel_data[channel] = processed_value
                        
                        if self.osc_enabled.get() and self.channel_enabled[channel].get() and self.osc_client:
                            self.osc_client.send_message(f"/muse/eeg/{channel}", float(processed_value))
                
                if self.osc_enabled.get() and self.osc_client:
                    all_values = [float(self.channel_data[ch]) for ch in self.channels 
                                 if self.channel_enabled[ch].get()]
                    if all_values:
                        self.osc_client.send_message("/muse/eeg/all", all_values)
                
            except Exception as e:
                if self.streaming:
                    self.log_message(f"EEG error: {str(e)}")
                time.sleep(0.1)
    
    def stream_acc_data(self):
        """Stream accelerometer data"""
        while self.streaming and self.acc_inlet:
            try:
                sample, timestamp = self.acc_inlet.pull_sample(timeout=1.0)
                
                if sample is None:
                    continue
                
                if len(sample) >= 3:
                    self.acc_data['x'] = sample[0]
                    self.acc_data['y'] = sample[1]
                    self.acc_data['z'] = sample[2]
                    
                    if self.osc_enabled.get() and self.acc_enabled.get() and self.osc_client:
                        self.osc_client.send_message("/muse/acc", 
                                                    [float(sample[0]), float(sample[1]), float(sample[2])])
                
            except Exception as e:
                if self.streaming:
                    self.log_message(f"ACC error: {str(e)}")
                time.sleep(0.1)
    
    def stream_gyro_data(self):
        """Stream gyroscope data"""
        while self.streaming and self.gyro_inlet:
            try:
                sample, timestamp = self.gyro_inlet.pull_sample(timeout=1.0)
                
                if sample is None:
                    continue
                
                if len(sample) >= 3:
                    self.gyro_data['x'] = sample[0]
                    self.gyro_data['y'] = sample[1]
                    self.gyro_data['z'] = sample[2]
                    
                    if self.osc_enabled.get() and self.gyro_enabled.get() and self.osc_client:
                        self.osc_client.send_message("/muse/gyro",
                                                     [float(sample[0]), float(sample[1]), float(sample[2])])
                
            except Exception as e:
                if self.streaming:
                    self.log_message(f"GYRO error: {str(e)}")
                time.sleep(0.1)
    
    def stream_ppg_data(self):
        """Stream PPG data"""
        while self.streaming and self.ppg_inlet:
            try:
                sample, timestamp = self.ppg_inlet.pull_sample(timeout=1.0)
                
                if sample is None:
                    continue
                
                if len(sample) >= 3:
                    self.ppg_data['ppg1'] = sample[0]
                    self.ppg_data['ppg2'] = sample[1]
                    self.ppg_data['ppg3'] = sample[2]
                    
                    if self.osc_enabled.get() and self.ppg_enabled.get() and self.osc_client:
                        self.osc_client.send_message("/muse/ppg",
                                                     [float(sample[0]), float(sample[1]), float(sample[2])])
                
            except Exception as e:
                if self.streaming:
                    self.log_message(f"PPG error: {str(e)}")
                time.sleep(0.1)
                
    def apply_osc_settings(self):
        """Apply OSC configuration"""
        try:
            ip = self.osc_ip.get()
            port = self.osc_port.get()
            
            self.osc_client = udp_client.SimpleUDPClient(ip, port)
            self.log_message(f"OSC: {ip}:{port}")
            self.osc_status.config(text=f"OSC: Ready ({ip}:{port})", fg="#00aaff")
            
        except Exception as e:
            self.log_message(f"OSC error: {str(e)}")
            self.osc_status.config(text="OSC: Error", fg="#ff4444")
            
    def update_display(self):
        """Update display elements"""
        # Handle graph visibility in correct order
        # First, unpack all frames
        frames_to_show = []
        
        if self.show_eeg_graphs.get():
            frames_to_show.append(('eeg', self.eeg_graph_frame))
            for channel in self.channels:
                self.eeg_graphs[channel].add_point(self.channel_data[channel])
        else:
            self.eeg_graph_frame.pack_forget()
        
        if self.show_acc_graphs.get():
            frames_to_show.append(('acc', self.acc_graph_frame))
            for axis in ['x', 'y', 'z']:
                self.acc_graphs[axis].add_point(self.acc_data[axis])
        else:
            self.acc_graph_frame.pack_forget()
        
        if self.show_gyro_graphs.get():
            frames_to_show.append(('gyro', self.gyro_graph_frame))
            for axis in ['x', 'y', 'z']:
                self.gyro_graphs[axis].add_point(self.gyro_data[axis])
        else:
            self.gyro_graph_frame.pack_forget()
        
        if self.show_ppg_graphs.get():
            frames_to_show.append(('ppg', self.ppg_graph_frame))
            for channel in ['ppg1', 'ppg2', 'ppg3']:
                self.ppg_graphs[channel].add_point(self.ppg_data[channel])
        else:
            self.ppg_graph_frame.pack_forget()
        
        # Now pack frames in order
        for name, frame in frames_to_show:
            if not frame.winfo_ismapped():
                frame.pack(fill='x', pady=5)
        
        # Update OSC status
        if self.osc_enabled.get() and self.osc_client:
            self.osc_status.config(text=f"OSC: Active", fg="#44ff44")
        elif self.osc_client:
            self.osc_status.config(text=f"OSC: Ready (disabled)", fg="#00aaff")
        else:
            self.osc_status.config(text="OSC: Not configured", fg="gray")
        
        # Schedule next update
        self.root.after(50, self.update_display)  # 20 Hz update rate


def main():
    """Main entry point"""
    root = tk.Tk()
    app = Reswav(root)
    root.mainloop()


if __name__ == "__main__":
    main()
