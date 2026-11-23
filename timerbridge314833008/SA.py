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

device_model = 'TimerBridge_314833008'
IDF_list = ['TimerCommand-I_314833008']
ODF_list = ['TimerNotify-O_314833008']
device_id = '8ebf0cf4-4f1d-4ad1-949d-e5526ddc26df'
device_name = 'timerbridge314833008'
exec_interval = 1  # IDF/ODF interval


# IDF: push the oldest Discord command not yet acknowledged by SmartTimer
def TimerCommand_I_314833008():
    return smart_timer.next_command()


# ODF: SmartTimer event forwarded by IoTtalk; Bot notifies Discord afterwards
def TimerNotify_O_314833008(data):
    print("[RAW ODF]", repr(data)[:200], flush=True)
    smart_timer.receive_event(data)


def on_register(r):
    print(f'Device name: {r["d_name"]}')
