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

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_audio_devices():
    """测试音频设备检测"""
    logger.info("=" * 50)
    logger.info("音频设备检测测试")
    logger.info("=" * 50)
    
    p = pyaudio.PyAudio()
    device_count = p.get_device_count()
    
    logger.info(f"检测到 {device_count} 个音频设备")
    
    for i in range(device_count):
        try:
            info = p.get_device_info_by_index(i)
            logger.info(f"设备 {i}: {info['name']}")
            logger.info(f"  输入声道: {info['maxInputChannels']}")
            logger.info(f"  输出声道: {info['maxOutputChannels']}")
            logger.info(f"  默认采样率: {info['defaultSampleRate']}")
        except Exception as e:
            logger.error(f"检查设备 {i} 时出错: {e}")
    
    p.terminate()

def test_audio_playback():
    """测试音频播放功能"""
    logger.info("=" * 50)
    logger.info("音频播放测试")
    logger.info("=" * 50)
    
    # 音频参数
    sample_rate = 48000
    duration = 3  # 3秒测试音频
    frequency = 440  # 440Hz正弦波
    
    # 生成测试音频
    t = np.linspace(0, duration, int(sample_rate * duration), False)
    # 生成440Hz正弦波
    audio_data = np.sin(2 * np.pi * frequency * t)
    # 转换为16位整数
    audio_data = (audio_data * 32767).astype(np.int16)
    
    # 双声道音频（左右声道相同）
    stereo_audio = np.column_stack((audio_data, audio_data)).flatten()
    
    try:
        p = pyaudio.PyAudio()
        
        # 查找输出设备
        output_device = None
        for i in range(p.get_device_count()):
            info = p.get_device_info_by_index(i)
            if info['maxOutputChannels'] >= 2:
                output_device = i
                logger.info(f"使用输出设备: {info['name']}")
                break
        
        if output_device is None:
            logger.error("未找到合适的输出设备")
            return
        
        # 创建音频流
        stream = p.open(
            format=pyaudio.paInt16,
            channels=2,
            rate=sample_rate,
            output=True,
            output_device_index=output_device
        )
        
        logger.info("开始播放测试音频...")
        
        # 播放音频
        stream.write(stereo_audio.tobytes())
        
        # 等待播放完成
        time.sleep(duration + 0.5)
        
        # 清理
        stream.stop_stream()
        stream.close()
        p.terminate()
        
        logger.info("测试音频播放完成")
        
    except Exception as e:
        logger.error(f"音频播放测试失败: {e}")

def test_audio_processing():
    """测试音频处理功能"""
    logger.info("=" * 50)
    logger.info("音频处理测试")
    logger.info("=" * 50)
    
    # 模拟从服务器接收的音频数据
    chunk_size = 1024
    sample_rate = 48000
    
    # 生成模拟的双麦克风数据
    t = np.linspace(0, chunk_size/sample_rate, chunk_size, False)
    
    # MIC1: 440Hz正弦波
    mic1_data = np.sin(2 * np.pi * 440 * t)
    mic1_data = (mic1_data * 32767).astype(np.int16)
    
    # MIC2: 880Hz正弦波
    mic2_data = np.sin(2 * np.pi * 880 * t)
    mic2_data = (mic2_data * 32767).astype(np.int16)
    
    # 测试声道合并
    def combine_channels(mic1_samples, mic2_samples, mic1_volume=1.0, mic2_volume=1.0):
        """合并双声道音频数据"""
        # 应用音量控制
        mic1_volume_adjusted = [int(sample * mic1_volume) for sample in mic1_samples]
        mic2_volume_adjusted = [int(sample * mic2_volume) for sample in mic2_samples]
        
        # 交错合并左右声道
        combined_samples = []
        for i in range(len(mic1_volume_adjusted)):
            combined_samples.append(mic1_volume_adjusted[i])  # 左声道
            combined_samples.append(mic2_volume_adjusted[i])  # 右声道
        
        # 转换为bytes
        audio_data = struct.pack(f'{len(combined_samples)}h', *combined_samples)
        return audio_data
    
    # 测试不同音量设置
    test_cases = [
        (1.0, 1.0, "正常音量"),
        (0.5, 1.0, "MIC1降低50%"),
        (1.0, 0.5, "MIC2降低50%"),
        (0.0, 1.0, "MIC1静音"),
        (1.0, 0.0, "MIC2静音")
    ]
    
    for mic1_vol, mic2_vol, description in test_cases:
        logger.info(f"测试: {description}")
        try:
            combined_audio = combine_channels(mic1_data, mic2_data, mic1_vol, mic2_vol)
            logger.info(f"  成功合并音频数据，大小: {len(combined_audio)} 字节")
        except Exception as e:
            logger.error(f"  音频合并失败: {e}")
    
    logger.info("音频处理测试完成")

def main():
    """主测试函数"""
    logger.info("Windows音频客户端功能测试")
    logger.info("=" * 50)
    
    try:
        # 测试音频设备检测
        test_audio_devices()
        
        # 测试音频播放
        test_audio_playback()
        
        # 测试音频处理
        test_audio_processing()
        
        logger.info("=" * 50)
        logger.info("所有测试完成")
        
    except Exception as e:
        logger.error(f"测试过程中出错: {e}")

if __name__ == "__main__":
    main()