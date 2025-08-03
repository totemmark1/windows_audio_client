from local_audio_data import*
from rp_audio_data import*




def discover_audio_devices():
    '''Discovers and returns a list of available audio devices, both local and remote.'''
    device_list = []
    device_list.append(get_local_audio_devices())
    device_list.append(get_remote_audio_devices())
    pass

def start_streaming(device_ID):
    '''Starts streaming audio from the specified device ID.'''
    '''return a handle to nodejs caller that can be used to constantly fetch audio data.'''

    # Fetch audioframe data
    # process to PCM16 data

    stream_handle = None
    # Implement the logic to start streaming audio from the device
    return stream_handle


    pass

def stop_streaming(device_ID):
    '''Stops streaming audio from the specified device ID.'''
    pass    
