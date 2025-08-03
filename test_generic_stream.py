#!/usr/bin/env python3
"""
GenericAudioStream 测试脚本
演示如何使用统一的音频流接口
"""

import asyncio
import time
from generic_stream import GenericAudioStream
import logging

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


async def test_local_audio():
    """测试本地音频流"""
    print("=== 测试本地音频流 ===")
    
    # 创建本地音频流实例 (使用默认设备)
    stream = GenericAudioStream(use_remote=False, device_index=0)
    
    try:
        # 启动音频流
        await stream.start()
        print("本地音频流已启动")
        
        # 等待一会儿让音频流稳定
        await asyncio.sleep(2)
        
        # 读取一些音频数据
        for i in range(10):
            audio_data = stream.read()
            
            if audio_data is not None:
                print(f"第{i+1}次读取: 获得 {len(audio_data)} 个采样点")
            else:
                print(f"第{i+1}次读取: 无数据")
            
            await asyncio.sleep(0.5)
        
        # 打印统计信息
        print("\n统计信息:")
        stream.print_stats()
        
    except Exception as e:
        logger.error(f"测试本地音频流时出错: {e}")
    finally:
        # 停止音频流
        await stream.stop()
        print("本地音频流已停止")


async def test_remote_audio():
    """测试远程音频流"""
    print("\n=== 测试远程音频流 ===")
    
    # 创建远程音频流实例
    stream = GenericAudioStream(
        use_remote=True,
        hostname="ws://localhost:8765",  # 假设的服务器地址
        username="test_user"
    )
    
    try:
        # 启动远程音频流
        await stream.start()
        print("远程音频流已启动")
        
        # 等待连接建立
        await asyncio.sleep(2)
        
        # 尝试读取一些数据
        for i in range(5):
            audio_data = stream.read()
            
            if audio_data is not None:
                print(f"远程第{i+1}次读取: 获得 {len(audio_data)} 个采样点")
            else:
                print(f"远程第{i+1}次读取: 无数据")
            
            await asyncio.sleep(1)
        
        # 打印统计信息
        print("\n远程流统计信息:")
        stream.print_stats()
        
    except Exception as e:
        logger.error(f"测试远程音频流时出错: {e}")
    finally:
        # 停止音频流
        await stream.stop()
        print("远程音频流已停止")


async def test_audio_processing():
    """测试音频数据处理"""
    print("\n=== 测试音频数据处理 ===")
    
    stream = GenericAudioStream(use_remote=False, device_index=0)
    
    try:
        await stream.start()
        print("开始音频数据处理测试...")
        
        # 收集一些音频数据进行分析
        audio_samples = []
        for i in range(20):
            data = stream.read()
            if data is not None:
                audio_samples.append(data)
            await asyncio.sleep(0.1)
        
        if audio_samples:
            # 分析音频数据
            total_samples = sum(len(sample) for sample in audio_samples)
            print(f"收集到 {len(audio_samples)} 个音频块")
            print(f"总采样点数: {total_samples}")
            print(f"平均块大小: {total_samples / len(audio_samples):.1f}")
            
            # 计算音频电平
            if len(audio_samples) > 0:
                import numpy as np
                combined = np.concatenate(audio_samples)
                rms = np.sqrt(np.mean(combined.astype(np.float32) ** 2))
                print(f"RMS电平: {rms:.2f}")
        else:
            print("未收集到音频数据")
        
    except Exception as e:
        logger.error(f"音频处理测试出错: {e}")
    finally:
        await stream.stop()


def test_synchronous_read():
    """测试同步读取方式"""
    print("\n=== 测试同步读取 ===")
    
    async def run_sync_test():
        stream = GenericAudioStream(use_remote=False, device_index=0)
        
        try:
            await stream.start()
            print("同步读取测试开始...")
            
            # 等待缓冲区填充
            await asyncio.sleep(1)
            
            # 同步方式读取数据
            for i in range(5):
                data = stream.read(512)  # 指定块大小
                if data is not None:
                    print(f"同步读取 {i+1}: {len(data)} 采样点")
                else:
                    print(f"同步读取 {i+1}: 无数据")
                time.sleep(0.2)  # 使用同步睡眠
            
        finally:
            await stream.stop()
    
    asyncio.run(run_sync_test())


async def main():
    """主测试函数"""
    print("GenericAudioStream 功能测试")
    print("=" * 50)
    
    try:
        # 测试本地音频流
        await test_local_audio()
        
        # 测试音频数据处理
        await test_audio_processing()
        
        # 测试远程音频流 (如果服务器可用)
        try:
            await asyncio.wait_for(test_remote_audio(), timeout=10)
        except asyncio.TimeoutError:
            print("远程音频流测试超时 (这是正常的，如果没有服务器运行)")
        except Exception as e:
            print(f"远程音频流测试跳过: {e}")
        
        print("\n所有测试完成!")
        
    except KeyboardInterrupt:
        print("\n用户中断测试")
    except Exception as e:
        logger.error(f"测试过程中出错: {e}")


if __name__ == "__main__":
    # 运行测试
    print("开始测试 GenericAudioStream...")
    asyncio.run(main())
    
    # 运行同步测试
    test_synchronous_read()
