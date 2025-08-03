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
import base64

# A generic audio stream class that resembles pyaudio.Stream
# This class can be used to handle both local and remote audio streams

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)



class GenericAudioStream:
    """通用音频流类 - 提供统一的PCM音频流读取接口"""
    def __init__(self, use_remote=False, hostname=None, username=None, device_index=None):
        """初始化音频流"""
        self.sample_rate = 16000 
        self.use_remote = use_remote
        self.hostname = hostname
        self.username = username
        self.device_index = device_index
        
        # 目标音频参数
        self.target_chunk_size = 1024
        self.target_channels = 1
        self.target_sample_rate = 16000

        # 源音频参数
        self.source_chunk_size = self.target_chunk_size
        self.source_channels = 2
        self.source_sample_rate = self.target_sample_rate

        # 音频相关对象
        self.audio_thread: Optional[threading.Thread] = None
        self.audio_stream: Optional[pyaudio.Stream] = None
        self.pyaudio_instance: Optional[pyaudio.PyAudio] = None
        
        # 音频缓冲区（线程安全）
        self.audio_buffer = deque(maxlen=100)
        self.buffer_lock = threading.Lock()
        
        # 控制标志
        self.is_running = False
        self.stop_event = threading.Event()
        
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
        


    async def start(self, device_index=None):
        """启动音频流"""
        self.stats['start_time'] = time.time()
        self.is_running = True
        self.stop_event.clear()
        
        if device_index is not None:
            self.device_index = device_index
            
        if self.use_remote:
            # 远程音频流处理逻辑
            if not self.hostname:
                raise ValueError("Hostname must be provided for remote audio streaming.")
            
            # 启动远程连接任务
            self.audio_thread = threading.Thread(target=self._run_remote_client, daemon=True)
            self.audio_thread.start()
            
            logger.info("远程音频流已启动")
        else:
            # 本地音频流处理逻辑
            if self.device_index is None:
                raise ValueError("Device index must be provided for local audio streaming.")
                
            # 启动本地音频流任务
            self.audio_thread = threading.Thread(target=self._run_local_client, daemon=True)
            self.audio_thread.start()
            
            logger.info(f"本地音频流已启动，设备索引: {self.device_index}")
            
        return True 

    async def stop(self):
        """停止音频流"""
        logger.info("正在停止音频流...")
        self.is_running = False
        self.stop_event.set()
        
        # 关闭WebSocket连接
        if self.websocket is not None:
            try:
                await self.websocket.close()
                logger.info("WebSocket连接已关闭")
            except Exception as e:
                logger.error(f"关闭WebSocket连接时出错: {e}")
        
        # 关闭本地音频流
        if self.audio_stream is not None:
            try:
                self.audio_stream.stop_stream()
                self.audio_stream.close()
                logger.info("本地音频流已停止")
            except Exception as e:
                logger.error(f"停止本地音频流时出错: {e}")
        
        # 关闭PyAudio实例
        if self.pyaudio_instance is not None:
            try:
                self.pyaudio_instance.terminate()
                logger.info("PyAudio实例已关闭")
            except Exception as e:
                logger.error(f"关闭PyAudio实例时出错: {e}")
        
        # 等待线程结束
        if self.audio_thread and self.audio_thread.is_alive():
            self.audio_thread.join(timeout=2.0)
            
        self.connected = False
        logger.info("音频流已完全停止")
        
    
    def read(self, chunk_size=None):
        """
        统一的PCM音频流读取接口
        返回: numpy数组格式的PCM16音频数据，如果没有数据则返回None
        """
        if chunk_size is None:
            chunk_size = self.target_chunk_size
            
        with self.buffer_lock:
            if self.audio_buffer:
                data = self.audio_buffer.popleft()
                # 确保返回正确的chunk大小
                if len(data) >= chunk_size:
                    # 如果数据大于请求大小，分割数据
                    result = data[:chunk_size]
                    if len(data) > chunk_size:
                        # 将剩余数据放回缓冲区前端
                        self.audio_buffer.appendleft(data[chunk_size:])
                    return result
                else:
                    return data
            else:
                # 缓冲区为空
                if self.is_running:
                    self.stats['buffer_underruns'] += 1
                return None

    def combine_channels(self, mic1_data, mic2_data):
        """合并双声道音频数据"""
        try:
            # 解码base64数据
            if isinstance(mic1_data, str):
                mic1_bytes = base64.b64decode(mic1_data)
                mic1_array = np.frombuffer(mic1_bytes, dtype=np.int16)
            else:
                mic1_array = np.array(mic1_data, dtype=np.int16)
                
            if isinstance(mic2_data, str):
                mic2_bytes = base64.b64decode(mic2_data)
                mic2_array = np.frombuffer(mic2_bytes, dtype=np.int16)
            else:
                mic2_array = np.array(mic2_data, dtype=np.int16)
            
            # 应用音量控制
            mic1_array = (mic1_array * self.mic1_volume).astype(np.int16)
            mic2_array = (mic2_array * self.mic2_volume).astype(np.int16)
            
            # 混合两个声道 (简单平均)
            min_length = min(len(mic1_array), len(mic2_array))
            mixed = (mic1_array[:min_length].astype(np.int32) + 
                    mic2_array[:min_length].astype(np.int32)) // 2
            
            return mixed.astype(np.int16)
            
        except Exception as e:
            logger.error(f"合并声道失败: {e}")
            return np.array([], dtype=np.int16)

    def process_net_audio_data(self, frame: dict):
        """处理树莓派接收到的音频帧"""
        try:
            # 提取音频数据
            mic1_data = frame['channels']['mic1']['data']
            mic2_data = frame['channels']['mic2']['data']
            
            # 更新统计信息
            self.stats['mic1_level'] = frame['stats']['mic1_level']
            self.stats['mic2_level'] = frame['stats']['mic2_level']
            
            # 合并声道
            audio_data = self.combine_channels(mic1_data, mic2_data)
            
            # 降采样到目标采样率
            if self.source_sample_rate and self.source_sample_rate != self.target_sample_rate:
                ratio = self.source_sample_rate / self.target_sample_rate
                if ratio > 1:
                    audio_data = audio_data[::int(ratio)]

            # 确保数据格式为PCM16
            if isinstance(audio_data, bytes):
                audio_data = np.frombuffer(audio_data, dtype=np.int16)
            elif not isinstance(audio_data, np.ndarray):
                audio_data = np.array(audio_data, dtype=np.int16)

            # 添加到缓冲区
            if len(audio_data) > 0:
                with self.buffer_lock:
                    self.audio_buffer.append(audio_data)
                
                # 更新统计信息
                self.stats['packets_received'] += 1
                self.stats['bytes_received'] += len(audio_data) * 2  # 2 bytes per sample
            
            logger.debug(f"处理音频帧: MIC1电平={self.stats['mic1_level']:.3f}, MIC2电平={self.stats['mic2_level']:.3f}, 数据长度={len(audio_data)}")
            
        except Exception as e:
            logger.error(f"处理音频帧失败: {e}")

    def process_local_audio_data(self, audio_data):
        """处理本地音频流数据"""
        try:
            # 将音频数据转换为PCM16格式
            if isinstance(audio_data, bytes):
                audio_data = np.frombuffer(audio_data, dtype=np.int16)
            elif not isinstance(audio_data, np.ndarray):
                audio_data = np.array(audio_data, dtype=np.int16)
            
            # 如果是双声道，转换为单声道
            if len(audio_data.shape) > 1 or (self.source_channels == 2 and self.target_channels == 1):
                if len(audio_data) > 0:
                    # 重新整形为双声道
                    stereo_data = audio_data.reshape(-1, 2)
                    # 混合为单声道
                    audio_data = np.mean(stereo_data, axis=1).astype(np.int16)
            
            # 降采样到目标采样率（如果需要）
            if self.source_sample_rate and self.source_sample_rate != self.target_sample_rate:
                ratio = self.source_sample_rate / self.target_sample_rate
                if ratio > 1:
                    audio_data = audio_data[::int(ratio)]
            
            # 添加到缓冲区
            if len(audio_data) > 0:
                with self.buffer_lock:
                    self.audio_buffer.append(audio_data)
                
                # 更新统计信息
                self.stats['frames_played'] += 1
                self.stats['bytes_received'] += len(audio_data) * 2  # 2 bytes per sample
            
        except Exception as e:
            logger.error(f"处理本地音频流数据失败: {e}")

    async def handle_server_message(self, message: dict):
        """处理服务器消息"""
        try:
            msg_type = message.get("type")
            
            if msg_type == "connection_established":
                logger.info("已连接到服务器")
                config = message.get("config", {})
                logger.info(f"服务器配置: {config}")
                
                # 更新客户端配置以匹配服务器
                self.source_sample_rate = config.get("sample_rate", self.target_sample_rate)
                self.source_channels = config.get("channels", self.target_channels)
                self.source_chunk_size = config.get("chunk_size", self.target_chunk_size)
                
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
                self.process_net_audio_data(message)
                
            else:
                logger.warning(f"未知消息类型: {msg_type}")
                
        except Exception as e:
            logger.error(f"处理服务器消息时出错: {e}")
    
    def _run_remote_client(self):
        """在线程中运行远程客户端"""
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(self.connect_to_server())
        except Exception as e:
            logger.error(f"远程客户端线程出错: {e}")
        finally:
            try:
                loop.close()
            except:
                pass
    
    def _run_local_client(self):
        """在线程中运行本地客户端"""
        try:
            self._setup_local_audio()
            self._local_audio_loop()
        except Exception as e:
            logger.error(f"本地客户端线程出错: {e}")
        finally:
            self._cleanup_local_audio()
    
    def _setup_local_audio(self):
        """设置本地音频流"""
        try:
            self.pyaudio_instance = pyaudio.PyAudio()
            
            # 获取设备信息以确定支持的采样率和声道数
            device_info = self.pyaudio_instance.get_device_info_by_index(self.device_index)
            logger.info(f"设备信息: {device_info['name']}, 最大输入声道: {device_info['maxInputChannels']}")
            
            # 设置源参数
            self.source_sample_rate = 16000
            self.source_channels = min(2, int(device_info['maxInputChannels']))
            
            self.audio_stream = self.pyaudio_instance.open(
                format=pyaudio.paInt16,
                channels=self.source_channels,
                rate=self.source_sample_rate,
                input=True,
                frames_per_buffer=self.target_chunk_size,
                input_device_index=self.device_index
            )
            
            logger.info(f"本地音频流已设置: {self.source_sample_rate}Hz, {self.source_channels}声道")
            self.connected = True
            
        except Exception as e:
            logger.error(f"设置本地音频流失败: {e}")
            raise
    
    def _local_audio_loop(self):
        """本地音频流循环"""
        while self.is_running and not self.stop_event.is_set():
            try:
                if self.audio_stream and self.audio_stream.is_active():
                    # 读取音频数据
                    audio_data = self.audio_stream.read(
                        self.target_chunk_size, 
                        exception_on_overflow=False
                    )
                    
                    if audio_data:
                        self.process_local_audio_data(audio_data)
                else:
                    time.sleep(0.01)
                    
            except Exception as e:
                logger.error(f"本地音频循环出错: {e}")
                time.sleep(0.1)
    
    def _cleanup_local_audio(self):
        """清理本地音频资源"""
        if self.audio_stream:
            try:
                if self.audio_stream.is_active():
                    self.audio_stream.stop_stream()
                self.audio_stream.close()
            except Exception as e:
                logger.error(f"清理音频流时出错: {e}")
        
        if self.pyaudio_instance:
            try:
                self.pyaudio_instance.terminate()
            except Exception as e:
                logger.error(f"清理PyAudio实例时出错: {e}")

    async def connect_to_server(self):
        """连接到服务器"""
        try:
            logger.info(f"正在连接到服务器: {self.hostname}")
            
            self.websocket = await websockets.connect(f"ws://{self.hostname}:8765")
            self.connected = True
            
            logger.info("WebSocket连接已建立")
            
            # 处理服务器消息
            async for message in self.websocket:
                if not self.is_running:
                    break
                    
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
    
    def get_stats(self):
        """获取音频流统计信息"""
        with self.buffer_lock:
            buffer_size = len(self.audio_buffer)
        
        current_stats = self.stats.copy()
        current_stats['buffer_size'] = buffer_size
        current_stats['is_running'] = self.is_running
        current_stats['connected'] = self.connected
        
        if self.stats['start_time']:
            current_stats['uptime'] = time.time() - self.stats['start_time']
        else:
            current_stats['uptime'] = 0
            
        return current_stats

    def set_volume(self, mic1_volume: float = 1.0, mic2_volume: float = 1.0):
        """设置音量控制"""
        self.mic1_volume = max(0.0, min(1.0, mic1_volume))
        self.mic2_volume = max(0.0, min(1.0, mic2_volume))
        logger.info(f"音量设置: MIC1={self.mic1_volume:.2f}, MIC2={self.mic2_volume:.2f}")
    
    async def print_stats_async(self):
        """异步打印统计信息"""
        while self.is_running and self.connected:
            await asyncio.sleep(10)  # 每10秒打印一次
            
            stats = self.get_stats()
            logger.info(
                f"音频流统计 - 运行时间: {stats['uptime']:.1f}s, "
                f"接收包数: {stats['packets_received']}, "
                f"播放帧数: {stats['frames_played']}, "
                f"缓冲区: {stats['buffer_size']}/100, "
                f"欠载: {stats['buffer_underruns']}, "
                f"MIC1电平: {stats['mic1_level']:.3f}, "
                f"MIC2电平: {stats['mic2_level']:.3f}"
            )
    
    def print_stats(self):
        """同步打印统计信息"""
        stats = self.get_stats()
        print(f"音频流统计:")
        print(f"  运行时间: {stats['uptime']:.1f}s")
        print(f"  接收包数: {stats['packets_received']}")
        print(f"  播放帧数: {stats['frames_played']}")
        print(f"  缓冲区: {stats['buffer_size']}/100")
        print(f"  欠载次数: {stats['buffer_underruns']}")
        print(f"  MIC1电平: {stats['mic1_level']:.3f}")
        print(f"  MIC2电平: {stats['mic2_level']:.3f}")
        print(f"  连接状态: {'已连接' if stats['connected'] else '未连接'}")
        print(f"  运行状态: {'运行中' if stats['is_running'] else '已停止'}")

    def is_active(self):
        """检查音频流是否处于活动状态"""
        return self.is_running and self.connected
    
    async def cleanup(self):
        """清理资源"""
        logger.info("开始清理资源...")
        await self.stop()
        logger.info("资源清理完成")


# 示例使用函数
async def example_usage():
    """演示如何使用GenericAudioStream类"""
    
    # 创建本地音频流实例
    local_stream = GenericAudioStream(use_remote=False, device_index=2)
    
    try:
        # 启动音频流
        await local_stream.start()
        
        print("开始读取音频数据...")
        for i in range(100):  # 读取100次
            # 统一的读取接口
            audio_data = local_stream.read()
            
            if audio_data is not None:
                print(f"读取到音频数据: {len(audio_data)} 采样点")
                # 在这里可以对音频数据进行处理
                # 例如: 播放、保存、分析等
            else:
                print("没有音频数据可读取")
            
            await asyncio.sleep(0.1)  # 100ms间隔
            
    except KeyboardInterrupt:
        print("用户中断")
    finally:
        # 停止音频流
        await local_stream.stop()
        
    print("示例完成")


# 远程音频流示例
async def example_remote_usage():
    """演示如何使用远程音频流"""
    
    # 创建远程音频流实例
    remote_stream = GenericAudioStream(
        use_remote=True, 
        hostname="rpgroup2",
        username="common"
    )
    
    try:
        # 启动远程音频流
        await remote_stream.start()
        
        print("开始读取远程音频数据...")
        for i in range(100):
            # 同样的读取接口
            audio_data = remote_stream.read()
            
            if audio_data is not None:
                print(f"读取到远程音频数据: {len(audio_data)} 采样点")
            else:
                print("没有远程音频数据可读取")
                
            await asyncio.sleep(0.1)
            
    except KeyboardInterrupt:
        print("用户中断")
    finally:
        await remote_stream.stop()


if __name__ == "__main__":
    # 运行本地示例
    print("运行本地音频流示例...")
    asyncio.run(example_remote_usage())



