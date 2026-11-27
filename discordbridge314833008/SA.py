
import libraries.discordbridge314833008_library.safuncs as safuncs

ServerURL = 'https://class.iottalk.tw' #For example: 'https://DomainName'
MQTT_broker = 'iot.iottalk.tw' # MQTT Broker address, for example: 'DomainName' or None = no MQTT support
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

device_model = 'DiscordBridge_314833008'
IDF_list = ['DiscordBrightness-I_314833008', 'DiscordColor-I_314833008']
ODF_list = []
device_id = '76575c91-0711-4006-b4da-218ba465212d'
device_name = 'discordbridge314833008'
exec_interval = 1  # IDF/ODF interval



def _sim_demo():
    # Dashboard IoTtalk Simulation demo running (iottalk_live.SIM_FLAG): pause the
    # 1 s re-send so Join 2 does not paint the real colour over the simulated one
    import json, os, time
    from pathlib import Path
    f = Path(os.getenv("SMARTLIFE_DATA", Path(__file__).resolve().parent.parent)) / "iottalk_sim.json"
    try:
        return json.loads(f.read_text("utf-8")).get("until", 0) > time.time()
    except (OSError, ValueError):
        return False

def DiscordBrightness_I_314833008():
    return None if _sim_demo() else safuncs.DiscordBrightness_I_314833008()

def DiscordColor_I_314833008():
    return None if _sim_demo() else safuncs.DiscordColor_I_314833008()




def on_register(r):
    print(f'Device name: {r["d_name"]}')    
    '''
    #You can write some SA routine code here, for example: 
    import time, DAI
    while True:
        DAI.push('Dummy_Sensor', [100, 200])  
        time.sleep(exec_interval)    
    '''


