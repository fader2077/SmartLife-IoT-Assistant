# SceneController: SmartScene life scenes + Workspace Manager as an IoTtalk device.
#   cd D:\iot\SmartLife\scenecontroller314833008
#   py DAI.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer
import scene

ServerURL = 'https://class.iottalk.tw'
MQTT_broker = 'iot.iottalk.tw'
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

device_model = 'SceneController_314833008'
IDF_list = ['SceneResult-I_314833008']
ODF_list = ['SceneCommand-O_314833008']
device_id = '30699392-3115-49ee-95d2-1909924c77ba'
device_name = 'scenecontroller314833008'
exec_interval = 1  # IDF/ODF interval


# IDF: scene results (text + Bulb colour)
def SceneResult_I_314833008():
    return smart_timer.next_event("scene")


# ODF: scene / workspace request forwarded by IoTtalk from TimerBridge
def SceneCommand_O_314833008(data):
    print("[RAW ODF]", repr(data)[:200], flush=True)
    scene.receive_command(data)


def on_register(r):
    print(f'Device name: {r["d_name"]}')
