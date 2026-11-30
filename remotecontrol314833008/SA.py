# Virtual remote on IoTtalk's official Remote_control device model
# (Knob1 = Bulb brightness, Knob2 = system volume, Switch1 = light on/off).
# Input comes from the Dashboard "遙控器" card; see remote.py.
#   cd D:\iot\SmartLife\remotecontrol314833008
#   py DAI.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import remote

ServerURL = 'https://class.iottalk.tw'
# HTTP push (DAN.push), not MQTT: on 2026-12-01 MQTT samples from this new
# device never reached the CSM while HTTP pushes did.
MQTT_broker = None

device_model = 'Remote_control'
IDF_list = ['Knob1', 'Knob2', 'Switch1']
ODF_list = []
device_id = '76659d68-220f-46c1-99d0-0ffb574e5bb7'
device_name = 'remotecontrol314833008'
exec_interval = 1


def _send(field):
    v = remote.idf(field)
    if v is not None:
        print("[Remote IDF]", field, v, flush=True)
    return v


def Knob1():
    return _send("knob1")


def Knob2():
    return _send("knob2")


def Switch1():
    return _send("switch1")


def on_register(r):
    print(f'Device name: {r["d_name"]}')
