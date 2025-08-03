# GenericAudioStream - 统一音频流接口

## 概述

`GenericAudioStream` 是一个通用的音频流类，提供了统一的接口来处理本地和远程音频流。无论音频源是本地音频设备还是远程树莓派服务器，都可以通过相同的 `read()` 方法来获取PCM音频数据。

## 主要特性

- **统一接口**: 通过 `read()` 方法统一访问本地和远程音频流
- **线程安全**: 使用线程安全的缓冲区管理音频数据
- **自动格式转换**: 自动将音频数据转换为PCM16格式
- **采样率转换**: 支持自动降采样到目标采样率
- **音量控制**: 支持独立的双声道音量控制
- **统计信息**: 提供详细的音频流统计信息
- **错误处理**: 完善的错误处理和日志记录

## 基本用法

### 本地音频流

```python
import asyncio
from generic_stream import GenericAudioStream

async def use_local_audio():
    # 创建本地音频流实例
    stream = GenericAudioStream(use_remote=False, device_index=0)
    
    try:
        # 启动音频流
        await stream.start()
        
        # 读取音频数据
        while True:
            audio_data = stream.read()  # 返回numpy数组(PCM16)
            
            if audio_data is not None:
                # 处理音频数据
                print(f"收到 {len(audio_data)} 个采样点")
                # 在这里可以播放、保存或分析音频数据
            else:
                # 没有数据可读
                await asyncio.sleep(0.01)
                
    finally:
        # 停止音频流
        await stream.stop()

# 运行
asyncio.run(use_local_audio())
```

### 远程音频流

```python
async def use_remote_audio():
    # 创建远程音频流实例
    stream = GenericAudioStream(
        use_remote=True,
        hostname="ws://192.168.1.100:8765",  # 树莓派服务器地址
        username="pi"
    )
    
    try:
        # 启动远程音频流
        await stream.start()
        
        # 读取远程音频数据
        while True:
            audio_data = stream.read()  # 同样的接口!
            
            if audio_data is not None:
                print(f"收到远程音频 {len(audio_data)} 个采样点")
                # 处理远程音频数据
            else:
                await asyncio.sleep(0.01)
                
    finally:
        await stream.stop()
```

## API 参考

### 构造函数

```python
GenericAudioStream(use_remote=False, hostname=None, username=None, device_index=None)
```

**参数:**
- `use_remote` (bool): 是否使用远程音频流
- `hostname` (str): 远程服务器WebSocket地址 (仅远程模式需要)
- `username` (str): 用户名 (可选)
- `device_index` (int): 本地音频设备索引 (仅本地模式需要)

### 主要方法

#### `async start(device_index=None)`
启动音频流。

#### `async stop()`
停止音频流并清理资源。

#### `read(chunk_size=None)`
读取PCM音频数据。
- **返回**: numpy数组(dtype=np.int16) 或 None
- **参数**: `chunk_size` - 可选，指定读取的采样点数

#### `set_volume(mic1_volume=1.0, mic2_volume=1.0)`
设置双声道音量控制 (仅适用于远程模式)。

#### `get_stats()`
获取音频流统计信息。

#### `print_stats()`
打印当前统计信息。

#### `is_active()`
检查音频流是否处于活动状态。

## 配置参数

### 目标音频参数
- `target_sample_rate`: 16000 Hz
- `target_channels`: 1 (单声道)
- `target_chunk_size`: 1024 采样点

### 缓冲区
- 最大缓冲区大小: 100个音频块
- 线程安全的双端队列实现

## 音频数据格式

所有通过 `read()` 方法返回的音频数据都是:
- **格式**: PCM16 (16位有符号整数)
- **采样率**: 16000 Hz
- **声道数**: 1 (单声道)
- **数据类型**: numpy.ndarray, dtype=numpy.int16

## 错误处理

类提供了完善的错误处理:
- 连接失败时自动重试
- 音频设备错误处理
- 缓冲区欠载检测
- 详细的错误日志

## 统计信息

可以通过 `get_stats()` 或 `print_stats()` 获取以下统计信息:
- 运行时间
- 接收的数据包数量
- 播放的帧数
- 缓冲区使用情况
- 缓冲区欠载次数
- 音频电平 (仅远程模式)

## 示例程序

运行测试脚本:
```bash
python test_generic_stream.py
```

## 依赖

- `pyaudio`: 本地音频处理
- `websockets`: 远程音频流连接
- `numpy`: 音频数据处理
- `asyncio`: 异步操作

## 注意事项

1. **设备权限**: 本地模式需要麦克风访问权限
2. **网络连接**: 远程模式需要网络连接到音频服务器
3. **缓冲区管理**: 建议定期调用 `read()` 避免缓冲区溢出
4. **资源清理**: 使用后务必调用 `stop()` 方法清理资源

## 故障排除

### 本地音频问题
- 检查设备索引是否正确
- 确认麦克风权限
- 检查音频设备是否被其他程序占用

### 远程音频问题
- 检查网络连接
- 确认服务器地址和端口
- 查看WebSocket连接日志
