# SmartLifeLink: the public device other groups join (docs/INTERFACE.md).
#   cd D:\iot\SmartLife\smartlifelink314833008
#   py DAI.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer
import peerlink

ServerURL = 'https://class.iottalk.tw'
MQTT_broker = 'iot.iottalk.tw'
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

device_model = 'SmartLifeLink_314833008'
IDF_list = ['FocusMode-I_314833008', 'Comfort-I_314833008', 'LifeEvent-I_314833008']
ODF_list = ['PeerMessage-O_314833008', 'PeerValue-O_314833008']
device_id = '74a5ed99-9ec5-411a-9494-4671625150dc'
device_name = 'smartlifelink314833008'
exec_interval = 1  # IDF/ODF interval

smart_timer.init_db()


def FocusMode_I_314833008():
    return peerlink.focus_mode()


def Comfort_I_314833008():
    return peerlink.comfort()


def LifeEvent_I_314833008():
    return peerlink.life_event()


def PeerMessage_O_314833008(data):
    print("[RAW ODF PeerMessage]", repr(data)[:160], flush=True)
    peerlink.receive_message(data)


def PeerValue_O_314833008(data):
    print("[RAW ODF PeerValue]", repr(data)[:80], flush=True)
    peerlink.receive_value(data)


def on_register(r):
    print(f'Device name: {r["d_name"]}')
