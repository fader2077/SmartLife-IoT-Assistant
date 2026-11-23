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

device_model = 'TripLogger_314833008'
IDF_list = []
ODF_list = ['Location-O_314833008']
device_id = 'f704dcc0-dfe0-449f-89ed-f26bf6a03516'
device_name = 'triplogger314833008'
exec_interval = 1  # IDF/ODF interval


# ODF: phone GPS (platform GPS Cyber Device, IDF Geolocation) via IoTtalk Join
def Location_O_314833008(data):
    # Do not print coordinates to the log (privacy); only the result status
    print("[GPS]", gps.receive_location(data).split(" ")[0], flush=True)


def on_register(r):
    print(f'Device name: {r["d_name"]}')
