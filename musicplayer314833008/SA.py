import sys
from pathlib import Path

# music.py / smart_timer.py live in the project root (D:\iot\SmartLife)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import music

ServerURL = 'https://class.iottalk.tw' #For example: 'https://DomainName'
MQTT_broker = 'iot.iottalk.tw' # MQTT Broker address, for example: 'DomainName' or None = no MQTT support
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

device_model = 'MusicPlayer_314833008'
IDF_list = ['MusicStatus-I_314833008']
ODF_list = ['MusicControl-O_314833008']
device_id = '82738573-f2d4-4ee5-8340-0d13e8953de9'
device_name = 'musicplayer314833008'
exec_interval = 1  # IDF/ODF interval


# IDF: auto-advance at track end, then push the oldest unreceived music event
def MusicStatus_I_314833008():
    return music.next_status()


# ODF: command forwarded by IoTtalk from TimerBridge (TimerCommand-I)
def MusicControl_O_314833008(data):
    print("[RAW ODF]", repr(data)[:200], flush=True)
    music.receive_command(data)


def on_register(r):
    print(f'Device name: {r["d_name"]}')
