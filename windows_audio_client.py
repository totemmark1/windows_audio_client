#!/usr/bin/env python3
"""
Windows WebSocket音频客户端
接收树莓派音频服务器的音频流并实时播放
支持双麦克风音频分离和音量控制
"""

import asyncio
import websockets
import json
import pyaudio
import struct
import threading
import time
import logging
import argparse
import sys
from typing import Optional, Dict, Any
from collections import deque
import numpy as np

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class WindowsAudioClient:
    """Windows音频客户端"""
    
    def __init__(self, 
                 sample_rate: int = 48000,
                 chunk_size: int = 1024,
                 channels: int = 2,
                 audio_format: int = pyaudio.paInt16,
                 buffer_size: int = 10):
        """
        初始化音频客户端
        
        Args:
            sample_rate: 采样率，默认48kHz
            chunk_size: 音频块大小，默认1024样本
            channels: 声道数，默认2
            audio_format: 音频格式，默认16位PCM
            buffer_size: 音频缓冲区大小（块数）
        """
        self.sample_rate = sample_rate
        self.chunk_size = chunk_size
        self.channels = channels
        self.format = audio_format
        self.buffer_size = buffer_size
        
        # 音频播放控制
        self.playing = False
        self.audio_thread: Optional[threading.Thread] = None
        self.audio_stream: Optional[pyaudio.Stream] = None
        self.pyaudio_instance: Optional[pyaudio.PyAudio] = None
        
        # 音频缓冲区（线程安全）
        self.audio_buffer = deque(maxlen=buffer_size)
        self.buffer_lock = threading.Lock()
        
        # 统计信息
        self.stats = {
            'packets_received': 0,
            'bytes_received': 0,
            'frames_played': 0,
            'buffer_underruns': 0,
            'start_time': None,
            'mic1_level': 0.0,
            'mic2_level': 0.0
        }
        
        # 音量控制
        self.mic1_volume = 1.0
        self.mic2_volume = 1.0
        
        # 连接状态
        self.connected = False
        self.websocket: Optional[websockets.WebSocketClientProtocol] = None
        
        logger.info(f"音频客户端初始化完成: {sample_rate}Hz, {channels}声道, 块大小{chunk_size}")
    
        self.use_remote = False

    def discover_mic_devices(self) -> list:
        """发现本地Mic设备"""
        p = pyaudio.PyAudio()
        device_count = p.get_device_count()
        logger.info(f"检测到 {device_count} 个音频设备")
        
        device_list = []
        
        for i in range(device_count):
            try:
                info = p.get_device_info_by_index(i)
                if info['maxInputChannels'] > 0:  # 只选择输入设备
                    device_info = {
                        "index": i,
                        "name": info['name'],
                        "maxInputChannels": info['maxInputChannels'],
                        "defaultSampleRate": info['defaultSampleRate']
                    }
                    device_list.append(device_info)
                    # logger.info(f"设备信息: {device_info}")
            except Exception as e:
                logger.error(f"获取设备 {i} 信息时出错: {e}")
        
        p.terminate()
        
        return device_list

    def connect_remote_mic(self, hostname: str, username: str) -> bool:
        """
        连接到远程树莓派Mic设备

        注意: 当前为存根方法，始终返回True。实际连接逻辑尚未实现。
        """
        try:
            # 这里可以添加连接远程设备的逻辑
            # 例如使用SSH或其他协议连接到树莓派
            logger.info(f"连接到远程设备 {hostname} 作为用户 {username}")
            return True
        
        except Exception as e:
            logger.error(f"连接远程设备失败: {e}")
            return False


    def find_audio_device(self) -> Optional[int]:
        """查找最佳的音频输出设备"""
        if not self.pyaudio_instance:
            self.pyaudio_instance = pyaudio.PyAudio()
        
        device_count = self.pyaudio_instance.get_device_count()
        logger.info(f"检测到 {device_count} 个音频设备")
        
        best_device = None

        
        for i in range(device_count):
            try:
                info = self.pyaudio_instance.get_device_info_by_index(i)
                if info['maxOutputChannels'] >= 2 and '扬声器' in info['name']:
                    best_device = i
                    logger.info(f"使用输出设备: {info['name']}")
                    break
            except Exception as e:
                logger.error(f"检查设备 {i} 时出错: {e}")
        
        return best_device
    
    def stream_audio(self, device_index: int,use_remote: bool = False) -> Optional[pyaudio.Stream]:
        """打开音频流"""



    # Audio data parsing functions

    def combine_channels(self, mic1_samples: list, mic2_samples: list) -> bytes:
        """合并双声道音频数据"""
        try:
            # 应用音量控制
            mic1_volume_adjusted = [int(sample * self.mic1_volume) for sample in mic1_samples]
            mic2_volume_adjusted = [int(sample * self.mic2_volume) for sample in mic2_samples]
            
            # 交错合并左右声道
            combined_samples = []
            for i in range(len(mic1_volume_adjusted)):
                combined_samples.append(mic1_volume_adjusted[i])  # 左声道
                combined_samples.append(mic2_volume_adjusted[i])  # 右声道
            
            # 转换为bytes
            audio_data = struct.pack(f'{len(combined_samples)}h', *combined_samples)
            return audio_data
            
        except Exception as e:
            logger.error(f"合并声道失败: {e}")
            # 返回静音数据
            silence = struct.pack(f'{self.chunk_size * self.channels}h', 
                                *([0] * (self.chunk_size * self.channels)))
            return silence
    
    def calculate_audio_level(self, samples: list) -> float:
        """计算音频电平（RMS）"""
        if not samples:
            return 0.0
        
        # 计算RMS
        sum_squares = sum(sample * sample for sample in samples)
        rms = (sum_squares / len(samples)) ** 0.5
        
        # 归一化到0-1范围
        return min(rms / 32768.0, 1.0)
    



    def audio_playback_loop(self):
        """音频播放循环（在单独线程中运行）"""
        try:
            logger.info("开始音频播放循环")
            
            while self.playing and self.audio_stream:
                try:
                    # 从缓冲区获取音频数据
                    audio_data = None
                    with self.buffer_lock:
                        if self.audio_buffer:
                            audio_data = self.audio_buffer.popleft()
                    
                    if audio_data:
                        # 播放音频数据
                        self.audio_stream.write(audio_data)
                        self.stats['frames_played'] += 1
                    else:
                        # 缓冲区为空，播放静音
                        silence = struct.pack(f'{self.chunk_size * self.channels}h', 
                                            *([0] * (self.chunk_size * self.channels)))
                        self.audio_stream.write(silence)
                        self.stats['buffer_underruns'] += 1
                    
                    # 每100帧打印统计信息
                    if self.stats['frames_played'] % 100 == 0:
                        buffer_size = len(self.audio_buffer)
                        logger.info(
                            f"播放统计: 帧数={self.stats['frames_played']}, "
                            f"缓冲区={buffer_size}/{self.buffer_size}, "
                            f"欠载={self.stats['buffer_underruns']}, "
                            f"MIC1={self.stats['mic1_level']:.3f}, "
                            f"MIC2={self.stats['mic2_level']:.3f}"
                        )
                    
                except Exception as e:
                    logger.error(f"音频播放错误: {e}")
                    break
                    
        except Exception as e:
            logger.error(f"音频播放循环异常: {e}")
        finally:
            logger.info("音频播放循环结束")
    
    async def start_audio_playback(self):
        """启动音频播放"""
        if self.playing:
            logger.warning("音频播放已在运行中")
            return
        
        try:
            # 初始化PyAudio
            if not self.pyaudio_instance:
                self.pyaudio_instance = pyaudio.PyAudio()
            
            # 查找音频设备
            audio_device_index = self.find_audio_device()
            if audio_device_index is None:
                raise Exception("未找到合适的音频设备")
            
            # 创建音频流
            self.audio_stream = self.pyaudio_instance.open(
                format=self.format,
                channels=self.channels,
                rate=self.sample_rate,
                output=True,
                output_device_index=audio_device_index,
                frames_per_buffer=self.chunk_size
            )
            
            logger.info(f"音频流已创建: 设备{audio_device_index}, {self.sample_rate}Hz, {self.channels}声道")
            
            # 启动音频播放
            self.playing = True
            self.stats['start_time'] = time.time()
            
            # 在单独线程中运行音频播放
            self.audio_thread = threading.Thread(
                target=self.audio_playback_loop,
                daemon=True
            )
            self.audio_thread.start()
            
            logger.info("音频播放已启动")
            
        except Exception as e:
            logger.error(f"启动音频播放失败: {e}")
            await self.stop_audio_playback()
            raise
    
    async def stop_audio_playback(self):
        """停止音频播放"""
        logger.info("停止音频播放...")
        
        self.playing = False
        
        # 等待音频线程结束
        if self.audio_thread and self.audio_thread.is_alive():
            self.audio_thread.join(timeout=2.0)
        
        # 关闭音频流
        if self.audio_stream:
            try:
                self.audio_stream.stop_stream()
                self.audio_stream.close()
            except Exception as e:
                logger.error(f"关闭音频流时出错: {e}")
            finally:
                self.audio_stream = None
        
        # 关闭PyAudio
        if self.pyaudio_instance:
            try:
                self.pyaudio_instance.terminate()
            except Exception as e:
                logger.error(f"关闭PyAudio时出错: {e}")
            finally:
                self.pyaudio_instance = None
        
        logger.info("音频播放已停止")
    
    def process_audio_frame(self, frame: dict):
        """处理接收到的音频帧"""
        """Output: PCM16 audio data"""
        try:
            # 提取音频数据
            mic1_data = frame['channels']['mic1']['data']
            mic2_data = frame['channels']['mic2']['data']
            
            # 更新统计信息
            self.stats['mic1_level'] = frame['stats']['mic1_level']
            self.stats['mic2_level'] = frame['stats']['mic2_level']
            
            # 合并声道
            audio_data = self.combine_channels(mic1_data, mic2_data)
            
            # Convert to PCM16
            if isinstance(audio_data, bytes):
                audio_data = np.frombuffer(audio_data, dtype=np.int16)
            else:
                audio_data = np.array(audio_data, dtype=np.int16)
            # 确保音频数据长度正确
            if len(audio_data) < self.chunk_size * self.channels:
                audio_data = np.pad(audio_data, (0, self.chunk_size * self.channels - len(audio_data)), mode='constant')
            elif len(audio_data) > self.chunk_size * self.channels:
                audio_data = audio_data[:self.chunk_size * self.channels]

            

            # 添加到缓冲区
            with self.buffer_lock:
                self.audio_buffer.append(audio_data)
            
            logger.debug(f"处理音频帧: MIC1电平={self.stats['mic1_level']:.3f}, MIC2电平={self.stats['mic2_level']:.3f}")

            # 更新统计信息

            self.stats['packets_received'] += 1
            self.stats['bytes_received'] += len(audio_data)
            
        except Exception as e:
            logger.error(f"处理音频帧失败: {e}")
    
    async def handle_server_message(self, message: dict):
        """处理服务器消息"""
        try:
            msg_type = message.get("type")
            
            if msg_type == "connection_established":
                logger.info("已连接到服务器")
                config = message.get("config", {})
                logger.info(f"服务器配置: {config}")
                
                # 更新客户端配置以匹配服务器
                self.sample_rate = config.get("sample_rate", self.sample_rate)
                self.channels = config.get("channels", self.channels)
                self.chunk_size = config.get("chunk_size", self.chunk_size)
                
                # 启动音频播放
                await self.start_audio_playback()
                
                # 请求开始流媒体
                await self.websocket.send(json.dumps({
                    "type": "start_streaming"
                }))
                
            elif msg_type == "streaming_started":
                logger.info("服务器已开始音频流媒体")
                
            elif msg_type == "streaming_stopped":
                logger.info("服务器已停止音频流媒体")
                
            elif msg_type == "audio_frame":
                # 处理音频帧
                self.process_audio_frame(message)
                
            else:
                logger.warning(f"未知消息类型: {msg_type}")
                
        except Exception as e:
            logger.error(f"处理服务器消息时出错: {e}")
    
    async def connect_to_server(self, server_url: str):
        """连接到服务器"""
        try:
            logger.info(f"正在连接到服务器: {server_url}")
            
            self.websocket = await websockets.connect(server_url)
            self.connected = True
            
            logger.info("WebSocket连接已建立")
            
            # 处理服务器消息
            async for message in self.websocket:
                try:
                    data = json.loads(message)
                    await self.handle_server_message(data)
                except json.JSONDecodeError:
                    logger.error(f"无效的JSON消息: {message}")
                except Exception as e:
                    logger.error(f"处理消息时出错: {e}")
                    
        except websockets.exceptions.ConnectionClosed:
            logger.info("服务器连接已关闭")
        except Exception as e:
            logger.error(f"连接服务器失败: {e}")
        finally:
            self.connected = False
            await self.stop_audio_playback()
    
    def set_volume(self, mic1_volume: float = 1.0, mic2_volume: float = 1.0):
        """设置音量控制"""
        self.mic1_volume = max(0.0, min(1.0, mic1_volume))
        self.mic2_volume = max(0.0, min(1.0, mic2_volume))
        logger.info(f"音量设置: MIC1={self.mic1_volume:.2f}, MIC2={self.mic2_volume:.2f}")
    
    async def print_stats(self):
        """定期打印统计信息"""
        while self.connected:
            await asyncio.sleep(10)  # 每10秒打印一次
            
            if self.stats['start_time']:
                uptime = time.time() - self.stats['start_time']
                buffer_size = len(self.audio_buffer)
                logger.info(
                    f"客户端统计 - 运行时间: {uptime:.1f}s, "
                    f"接收包数: {self.stats['packets_received']}, "
                    f"播放帧数: {self.stats['frames_played']}, "
                    f"缓冲区: {buffer_size}/{self.buffer_size}, "
                    f"欠载: {self.stats['buffer_underruns']}, "
                    f"MIC1电平: {self.stats['mic1_level']:.3f}, "
                    f"MIC2电平: {self.stats['mic2_level']:.3f}"
                )
    
    async def cleanup(self):
        """清理资源"""
        logger.info("开始清理资源...")
        
        # 停止音频播放
        await self.stop_audio_playback()
        
        # 关闭WebSocket连接
        if self.websocket:
            await self.websocket.close()
        
        logger.info("资源清理完成")
    
    async def run_client(self, server_url: str):
        """运行客户端"""
        try:
            # 启动统计信息打印任务
            stats_task = asyncio.create_task(self.print_stats())
            
            # 连接到服务器
            await self.connect_to_server(server_url)
            
        except KeyboardInterrupt:
            logger.info("收到中断信号，正在关闭客户端...")
        except Exception as e:
            logger.error(f"客户端运行时出错: {e}")
        finally:
            # 取消统计任务
            if 'stats_task' in locals():
                stats_task.cancel()
            
            # 清理资源
            await self.cleanup()


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='Windows WebSocket音频客户端')
    parser.add_argument('--server', default='ws://rpgroup2:8765', 
                       help='服务器地址 (默认: ws://rpgroup2:8765)')
    parser.add_argument('--sample-rate', type=int, default=48000, 
                       help='音频采样率 (默认: 48000)')
    parser.add_argument('--chunk-size', type=int, default=1024, 
                       help='音频块大小 (默认: 1024)')
    parser.add_argument('--channels', type=int, default=2, 
                       help='音频声道数 (默认: 2)')
    parser.add_argument('--buffer-size', type=int, default=10, 
                       help='音频缓冲区大小 (默认: 10)')
    parser.add_argument('--mic1-volume', type=float, default=1.0, 
                       help='MIC1音量 (0.0-1.0, 默认: 1.0)')
    parser.add_argument('--mic2-volume', type=float, default=1.0, 
                       help='MIC2音量 (0.0-1.0, 默认: 1.0)')
    parser.add_argument('--verbose', '-v', action='store_true', 
                       help='详细日志输出')
    
    args = parser.parse_args()
    
    # 设置日志级别
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    logger.info("=" * 50)
    logger.info("Windows WebSocket音频客户端")
    logger.info("=" * 50)
    logger.info(f"服务器地址: {args.server}")
    logger.info(f"配置: {args.sample_rate}Hz, {args.channels}声道, 块大小{args.chunk_size}")
    logger.info(f"缓冲区大小: {args.buffer_size}")
    logger.info(f"音量设置: MIC1={args.mic1_volume}, MIC2={args.mic2_volume}")
    logger.info("=" * 50)
    
    # 创建并运行客户端
    client = WindowsAudioClient(
        sample_rate=args.sample_rate,
        chunk_size=args.chunk_size,
        channels=args.channels,
        buffer_size=args.buffer_size
    )
    
    # 设置音量
    client.set_volume(args.mic1_volume, args.mic2_volume)
    
    try:
        asyncio.run(client.run_client(args.server))
    except KeyboardInterrupt:
        logger.info("客户端已关闭")
    except Exception as e:
        logger.error(f"客户端运行时出错: {e}")

if __name__ == "__main__":
    main()