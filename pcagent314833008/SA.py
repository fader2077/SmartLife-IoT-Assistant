# PCAgent: this computer as an IoTtalk device (main Python env).
#   cd D:\iot\SmartLife\pcagent314833008
#   py DAI.py
import sys
from pathlib import Path

# pc.py / smart_timer.py live in the project root (D:\iot\SmartLife)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer
import pc

ServerURL = 'https://class.iottalk.tw' #For example: 'https://DomainName'
MQTT_broker = 'iot.iottalk.tw' # MQTT Broker address, for example: 'DomainName' or None = no MQTT support
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

device_model = 'PCAgent_314833008'
IDF_list = ['PCStatus-I_314833008']
ODF_list = ['PCControl-O_314833008']
device_id = '2f805107-1968-4acb-a626-622a64465e05'
device_name = 'pcagent314833008'
exec_interval = 1  # IDF/ODF interval

_sampler = []


# IDF: push the oldest unreceived PC event (alerts, command replies, heartbeat)
def PCStatus_I_314833008():
    return smart_timer.next_event("pc")


# ODF: command forwarded by IoTtalk from TimerBridge (TimerCommand-I)
def PCControl_O_314833008(data):
    print("[RAW ODF]", repr(data)[:200], flush=True)
    pc.receive_command(data)


def on_register(r):
    print(f'Device name: {r["d_name"]}')
    if not _sampler:                  # re-registration must not add a thread
        _sampler.append(pc.start())
