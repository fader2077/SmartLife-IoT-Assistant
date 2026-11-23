# Run with the pose venv (mediapipe + opencv):
#   cd D:\iot\SmartLife\posemonitor314833008
#   ..\.venv-pose\Scripts\python.exe DAI.py
import sys
from pathlib import Path

# pose.py / smart_timer.py live in the project root (D:\iot\SmartLife)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer
import pose

ServerURL = 'https://class.iottalk.tw' #For example: 'https://DomainName'
MQTT_broker = 'iot.iottalk.tw' # MQTT Broker address, for example: 'DomainName' or None = no MQTT support
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

device_model = 'PoseMonitor_314833008'
IDF_list = ['Posture-I_314833008']
ODF_list = ['PoseControl-O_314833008']
device_id = 'c7c4da11-5823-45e5-baf4-35bd5f576c8d'
device_name = 'posemonitor314833008'
exec_interval = 1  # IDF/ODF interval


# IDF: push the oldest unreceived pose event (state changes / command replies)
def Posture_I_314833008():
    return smart_timer.next_event("pose")


# ODF: command forwarded by IoTtalk from TimerBridge (TimerCommand-I)
def PoseControl_O_314833008(data):
    print("[RAW ODF]", repr(data)[:200], flush=True)
    pose.receive_command(data)


def on_register(r):
    print(f'Device name: {r["d_name"]}')
