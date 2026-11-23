import sys
from pathlib import Path

# smart_timer.py lives in the project root (D:\iot\SmartLife)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer

ServerURL = 'https://class.iottalk.tw' #For example: 'https://DomainName'
MQTT_broker = 'iot.iottalk.tw' # MQTT Broker address, for example: 'DomainName' or None = no MQTT support
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

device_model = 'SmartTimer_314833008'
IDF_list = ['TimerEvent-I_314833008']
ODF_list = ['TimerControl-O_314833008']
device_id = 'ba13eb26-3ad6-4ace-b54f-07b3d9cd9725'
device_name = 'smarttimer314833008'
exec_interval = 1  # IDF/ODF interval


# IDF: run due jobs, then push the oldest event not yet received by TimerBridge
def TimerEvent_I_314833008():
    return smart_timer.next_event()


# ODF: command forwarded by IoTtalk from TimerBridge
def TimerControl_O_314833008(data):
    print("[RAW ODF]", repr(data)[:200], flush=True)
    smart_timer.receive_command(data)


def on_register(r):
    print(f'Device name: {r["d_name"]}')
