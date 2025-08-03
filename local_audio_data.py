#!/usr/bin/env python3
"""
Windows音频客户端测试脚本
测试音频设备检测和播放功能
"""

import pyaudio
import struct
import time
import logging
import numpy as np
import json

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def discover_audio_devices():
    p = pyaudio.PyAudio()
    device_count = p.get_device_count()
    print(f"检测到 {device_count} 个音频设备")
    device_list = []
    # generate a JSON response of the device list
    for i in range(device_count):
        try:
            info = p.get_device_info_by_index(i)
            device_info = {
                "id": i,
                "name": info['name'],
                "maxInputChannels": info['maxInputChannels'],
                "maxOutputChannels": info['maxOutputChannels'],
                "defaultSampleRate": info['defaultSampleRate']
            }
            device_list.append(device_info)
        except Exception as e:
            logger.error(f"获取设备 {i} 信息时出错: {e}")
    # generate a JSON response of the device list
    json_response = json.dumps(device_list, ensure_ascii=False)
    logger.info(f"设备列表: {json_response}")

    return device_list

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

def open_speaker_stream(device_ID):
    """Select a speaker device and generate an audio output stream handle"""
    logger.info(f"开始从设备 {device_ID} 流式传输音频")
    p = pyaudio.PyAudio()
    
    try:
        device_info = p.get_device_info_by_index(device_ID)
        output_stream = p.open(format=pyaudio.paInt16,
                        channels=device_info['maxOutputChannels'],
                        rate=int(device_info['defaultSampleRate']),
                        input=False,
                        output=True,
                        frames_per_buffer=1024,
                        output_device_index=device_ID)
        logger.info(f"成功打开设备 {device_ID} 的音频流")
        return output_stream
    
    except Exception as e:
        logger.error(f"打开设备 {device_ID} 的音频流时出错: {e}")
        return None
    


def start_playing(audio_data, output_stream):
    """开始播放音频流"""
    try:
        output_stream.write(audio_data)
        # logger.info("音频数据已写入输出流")
    except Exception as e:
        logger.error(f"播放音频数据时出错: {e}")


if __name__ == "__main__":
    json_file = discover_audio_devices()
    # print(json_file)
    id_selected = None

    # Find a microphone with 2 input channels
    for device in json_file:
        if 'Microphone' in device['name'] and device['maxInputChannels'] > 1:
            mic_device_id = device['id']
            # print device info
            print(f"Selected Device ID: {mic_device_id}, Name: {device['name']}")
            break

    # Find a speaker with 2 output channels
    for device in json_file:
        if '扬声器' in device['name'] and device['maxOutputChannels'] == 2:
            speaker_device_id = device['id']
            print(f"Selected Speaker ID: {speaker_device_id}, Name: {device['name']}")
            break
    
    mic_stream = open_mic_stream(mic_device_id)
    speaker_stream = open_speaker_stream(speaker_device_id)

    if mic_stream and speaker_stream:
        try:
            while True:
                # Read audio data from the microphone
                audio_data = mic_stream.read(1024, exception_on_overflow=False)
                # Play the audio data through the speaker
                start_playing(audio_data, speaker_stream)
        except KeyboardInterrupt:
            logger.info("停止音频流传输")
        finally:
            mic_stream.stop_stream()
            mic_stream.close()
            speaker_stream.stop_stream()
            speaker_stream.close()
            logger.info("音频流已关闭")
