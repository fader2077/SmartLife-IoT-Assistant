
import libraries.m2hw7314833008_library.safuncs as safuncs

ServerURL = 'https://class.iottalk.tw' #For example: 'https://DomainName'
MQTT_broker = 'iot.iottalk.tw' # MQTT Broker address, for example: 'DomainName' or None = no MQTT support
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

device_model = "M2_314833008"
device_name = "m2hw7314833008"

IDF_list = [
    "CO2_314833008",
    "Humidity_314833008",
    "Temperature_314833008"
]

ODF_list = []





def CO2_314833008():
    return safuncs.co2_i_314833008()


def Humidity_314833008():
    return safuncs.Humidity_I_314833008()


def Temperature_314833008():
    return safuncs.Temperature_I_314833008()





def on_register(r):
    print(f'Device name: {r["d_name"]}')    
    '''
    #You can write some SA routine code here, for example: 
    import time, DAI
    while True:
        DAI.push('Dummy_Sensor', [100, 200])  
        time.sleep(exec_interval)    
    '''


