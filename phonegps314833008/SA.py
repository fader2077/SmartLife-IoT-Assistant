import sys
from pathlib import Path

# gps.py / smart_timer.py live in the project root (D:\iot\SmartLife)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gps

ServerURL = 'https://class.iottalk.tw' #For example: 'https://DomainName'
MQTT_broker = 'iot.iottalk.tw' # MQTT Broker address, for example: 'DomainName' or None = no MQTT support
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

# Fixed device_id: the binding in the project survives restarts and phone
# page reloads (the platform GPS page creates a new device every reload).
device_model = 'PhoneGPS_314833008'
IDF_list = ['PhoneLocation-I_314833008']
ODF_list = []
device_id = '2e4c761c-dbb8-450a-9c86-915bf4376c0a'
device_name = 'phonegps314833008'
exec_interval = 1  # IDF/ODF interval


# IDF: next fix posted by the phone page ("lat,lng,accuracy")
def PhoneLocation_I_314833008():
    return gps.next_phone_fix()


def on_register(r):
    print(f'Device name: {r["d_name"]}')
