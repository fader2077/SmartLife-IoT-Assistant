# Shared M2 sensor instances (initialized once for all three IDFs).
from sensors import sensorSHT31_API, sensorCO2_API

m2_sht = sensorSHT31_API()
m2_sht.start()
m2_co2 = sensorCO2_API()
m2_co2.start()


def Humidity_I_314833008():
    data = m2_sht.getData()
    if data is None:
        return None
    return float(data[1])


def Temperature_I_314833008():
    data = m2_sht.getData()
    if data is None:
        return None
    return float(data[0])


def co2_i_314833008():
    data = m2_co2.getData()
    if data is None:
        return None
    return float(data)
