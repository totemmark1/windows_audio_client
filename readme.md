# Windows WebSocket Audio Client

This is a Windows client that receives audio streams from the Raspberry Pi audio server and plays them in real-time.

## Features

- Real-time audio streaming from Raspberry Pi dual microphone setup
- Dual channel audio playback (MIC1 and MIC2)
- Individual volume control for each microphone
- Audio buffer management to prevent underruns
- Automatic audio device detection
- Statistics and monitoring

## Installation

### Prerequisites

1. **Python 3.8 or higher**
2. **Windows 10/11**

### Install Dependencies

```bash
# Install required packages
pip install -r requirements_windows_client.txt
```

### PyAudio Installation Issues

If you encounter issues installing PyAudio on Windows, try these solutions:

1. **Use pipwin (recommended):**
   ```bash
   pip install pipwin
   pipwin install pyaudio
   ```

2. **Use conda:**
   ```bash
   conda install pyaudio
   ```

3. **Download pre-built wheel:**
   - Visit: https://www.lfd.uci.edu/~gohlke/pythonlibs/#pyaudio
   - Download the appropriate wheel for your Python version
   - Install with: `pip install PyAudio-0.2.11-cp39-cp39-win_amd64.whl`

## Usage

### Basic Usage

```bash
# Connect to default server (localhost:8765)
python windows_audio_client.py

# Connect to specific server
python windows_audio_client.py --server ws://192.168.1.100:8765

# With custom audio settings
python windows_audio_client.py --sample-rate 48000 --chunk-size 1024 --channels 2
```

### Advanced Options

```bash
# Set individual microphone volumes
python windows_audio_client.py --mic1-volume 0.8 --mic2-volume 0.6

# Adjust buffer size for better performance
python windows_audio_client.py --buffer-size 15

# Enable verbose logging
python windows_audio_client.py --verbose
```

### Command Line Arguments

| Argument | Default | Description |
|----------|---------|-------------|
| `--server` | `ws://localhost:8765` | WebSocket server URL |
| `--sample-rate` | `48000` | Audio sample rate (Hz) |
| `--chunk-size` | `1024` | Audio chunk size (samples) |
| `--channels` | `2` | Number of audio channels |
| `--buffer-size` | `10` | Audio buffer size (chunks) |
| `--mic1-volume` | `1.0` | MIC1 volume (0.0-1.0) |
| `--mic2-volume` | `1.0` | MIC2 volume (0.0-1.0) |
| `--verbose` | `False` | Enable verbose logging |

## Audio Configuration

### Supported Audio Formats

- **Sample Rate**: 48000 Hz (default), 44100 Hz, 16000 Hz
- **Channels**: 2 (stereo), 1 (mono)
- **Format**: 16-bit PCM
- **Chunk Size**: 1024 samples (default)

### Buffer Management

The client uses a circular buffer to manage audio data:

- **Buffer Size**: Configurable (default: 10 chunks)
- **Underrun Protection**: Automatic silence insertion
- **Overflow Protection**: Automatic buffer truncation

### Volume Control

- **MIC1 Volume**: Control left channel volume (0.0-1.0)
- **MIC2 Volume**: Control right channel volume (0.0-1.0)
- **Real-time**: Volume changes apply immediately

## Troubleshooting

### Common Issues

1. **"No audio device found"**
   - Check if audio drivers are installed
   - Try different audio devices
   - Run with `--verbose` for device detection details

2. **Audio stuttering or dropouts**
   - Increase buffer size: `--buffer-size 15`
   - Check network latency
   - Reduce chunk size: `--chunk-size 512`

3. **High CPU usage**
   - Increase chunk size: `--chunk-size 2048`
   - Reduce sample rate: `--sample-rate 44100`

4. **Connection issues**
   - Verify server is running
   - Check firewall settings
   - Verify server URL and port

### Performance Optimization

1. **For low-latency applications:**
   ```bash
   python windows_audio_client.py --chunk-size 512 --buffer-size 5
   ```

2. **For stable playback:**
   ```bash
   python windows_audio_client.py --chunk-size 2048 --buffer-size 20
   ```

3. **For high-quality audio:**
   ```bash
   python windows_audio_client.py --sample-rate 48000 --chunk-size 1024
   ```

## Monitoring

The client provides real-time statistics:

- **Packets Received**: Number of audio packets from server
- **Frames Played**: Number of audio frames sent to audio device
- **Buffer Status**: Current buffer utilization
- **Audio Levels**: Real-time MIC1 and MIC2 levels
- **Underruns**: Number of buffer underruns

## Network Requirements

- **Bandwidth**: ~1.5 Mbps for 48kHz stereo
- **Latency**: < 100ms recommended
- **Protocol**: WebSocket over TCP
- **Port**: 8765 (default)

## Security Notes

- The client connects to the server without authentication
- Audio data is transmitted in plain text
- Consider using WSS (WebSocket Secure) for production use
- Firewall rules may be required for network connectivity