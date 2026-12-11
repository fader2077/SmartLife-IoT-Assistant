# InfoHub: Taiwan weather, exchange rates, news, TRA / THSR / bus timetables
# as an IoTtalk device.
#   cd D:\iot\SmartLife\infohub314833008
#   py DAI.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer
import info

ServerURL = 'https://class.iottalk.tw'
MQTT_broker = 'iot.iottalk.tw'
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

device_model = 'InfoHub_314833008'
IDF_list = ['InfoResult-I_314833008', 'RainProb-I_314833008', 'OutdoorTemp-I_314833008']
ODF_list = ['InfoRequest-O_314833008']
device_id = 'e21a3aae-f8ca-47a1-b556-d0351a58338d'
device_name = 'infohub314833008'
exec_interval = 1  # IDF/ODF interval


# IDF: query results (text)
def InfoResult_I_314833008():
    return smart_timer.next_event("info")


# Numeric IDFs, one sample a minute. The logic that uses them lives in
# IoTtalk: Join 30 IDF function turns RainProb into RainAlert at >= 60 %,
# Join 31 join function subtracts OutdoorTemp from the M2 temperature.
_last = {}


def every_minute(name, value):
    import time
    if value is None or time.time() - _last.get(name, 0) < 60:
        return None
    _last[name] = time.time()
    return value


def RainProb_I_314833008():
    h = info.home()
    return every_minute("rain", h and h[0])


def OutdoorTemp_I_314833008():
    h = info.home()
    return every_minute("temp", h and h[1])


# ODF: info request forwarded by IoTtalk from TimerBridge
def InfoRequest_O_314833008(data):
    print("[RAW ODF]", repr(data)[:200], flush=True)
    info.receive_command(data)


def on_register(r):
    print(f'Device name: {r["d_name"]}')
    import agent
    agent.start_scheduler()       # due AI schedules -> new "ask" commands through IoTtalk
