# FunHub: entertainment / study gamification as an IoTtalk device.
#   cd D:\iot\SmartLife\funhub314833008
#   py DAI.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer
import funhub

ServerURL = 'https://class.iottalk.tw'
MQTT_broker = 'iot.iottalk.tw'
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

device_model = 'FunHub_314833008'
IDF_list = ['FunResult-I_314833008']
ODF_list = ['FunRequest-O_314833008']
device_id = '01ffbaab-d4d6-4364-8f9a-91b069bae68c'
device_name = 'funhub314833008'
exec_interval = 1  # IDF/ODF interval


# IDF: push the oldest unreceived FunHub result (text + local image paths)
def FunResult_I_314833008():
    return smart_timer.next_event("fun")


# ODF: request forwarded by IoTtalk from TimerBridge (TimerCommand-I)
def FunRequest_O_314833008(data):
    print("[RAW ODF]", repr(data)[:200], flush=True)
    funhub.receive_command(data)


def on_register(r):
    print(f'Device name: {r["d_name"]}')
