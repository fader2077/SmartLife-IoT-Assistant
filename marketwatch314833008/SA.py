# MarketWatch: Binance prices (query, record, alert) as an IoTtalk device.
#   cd D:\iot\SmartLife\marketwatch314833008
#   py DAI.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer
import market

ServerURL = 'https://class.iottalk.tw'
MQTT_broker = 'iot.iottalk.tw'
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

device_model = 'MarketWatch_314833008'
IDF_list = ['MarketEvent-I_314833008']
ODF_list = ['MarketRequest-O_314833008']
device_id = 'a83fa969-285c-486a-89aa-8a20144146b2'
device_name = 'marketwatch314833008'
exec_interval = 1  # IDF/ODF interval

_sampler = []


# IDF: replies, price alerts and the silent price heartbeat
def MarketEvent_I_314833008():
    return smart_timer.next_event("market")


# ODF: request forwarded by IoTtalk from TimerBridge (TimerCommand-I)
def MarketRequest_O_314833008(data):
    print("[RAW ODF]", repr(data)[:200], flush=True)
    market.receive_command(data)


def on_register(r):
    print(f'Device name: {r["d_name"]}')
    if not _sampler:                  # re-registration must not add a thread
        _sampler.append(market.start())
