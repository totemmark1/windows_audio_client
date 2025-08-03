import pyaudio
import struct
import time
import logging
import numpy as np
import json

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Read rp_remote.conf and get hostname and username
def check_hostname_and_username():
    try:
        with open('rp_remote.conf', 'r') as f:
            config = json.load(f)
            hostname = config.get('hostname')
            username = config.get('username')
            if not hostname or not username:
                raise ValueError("Hostname or username is missing in the configuration file.")
            return hostname, username
    except Exception as e:
        logger.error(f"读取配置文件时出错: {e}")
        return None, None

def discover_audio_devices():
    # Connect to raspberry pi remote
    hostname, username = check_hostname_and_username()
    if not hostname or not username:
        return []
    



def open_mic_stream(device_ID):
    """Select a microphone device and generate an audio input stream handle"""
    logger.info(f"开始从设备 {device_ID} 流式传输音频")
    p = pyaudio.PyAudio()
    
    try:
        device_info = p.get_device_info_by_index(device_ID)
        input_stream = p.open(format=pyaudio.paInt16,
                        channels=2,
                        rate=int(device_info['defaultSampleRate']),
                        input=True,
                        output=True,
                        frames_per_buffer=1024,
                        input_device_index=device_ID)
        logger.info(f"成功打开设备 {device_ID} 的音频流")
        return input_stream
    except Exception as e:
        logger.error(f"打开设备 {device_ID} 的音频流时出错: {e}")
        return None