import secrets

from svc.config.settings_state import Settings
from svc.db.repositories.device_repository import DeviceRepository
from svc.services import hvac_schedule_service
from svc.utilities.api_utils import register_home_automation_device, get_host_ip, get_all_garage_doors_status, get_thermostat_status


def register_garage_door(service_name: str, ip: str, port: int, max_nodes: int):
    with DeviceRepository() as database:
        api_key = database.get_existing_api_key(service_name, 'garage_door')
        nodes = []
        if api_key == None:
            response = register_home_automation_device(ip, port)
            api_key = response['api_key']
            nodes = response.get('nodes', [])
        else:
            get_all_garage_doors_status(api_key, f'http://{ip}:{port}')
        database.upsert_discovered_device(service_name, ip, port, api_key, max_nodes, nodes, 'garage_door')


def register_sump_pump(service_name: str, ip: str, port: int, max_nodes: int):
    with DeviceRepository() as database:
        existing_key = database.get_existing_api_key(service_name, 'sump_pump')
        api_key = existing_key if existing_key != None else secrets.token_hex(32)
        database.upsert_discovered_device(service_name, ip, port, api_key, max_nodes, [], 'sump_pump')

    hub = Settings.get_instance().Hub
    hub_host = hub.host if hub.host != None else get_host_ip()
    request = {'api_key': api_key, 'ip_address': hub_host, 'port': hub.port}
    register_home_automation_device(ip, port, request)


def register_thermostat(service_name: str, ip: str, port: int):
    with DeviceRepository() as database:
        api_key = database.get_existing_api_key(service_name, 'thermostat')
        if api_key == None:
            api_key = register_home_automation_device(ip, port)['api_key']
        else:
            get_thermostat_status(api_key, f'http://{ip}:{port}')
        device_id = database.upsert_discovered_device(service_name, ip, port, api_key, 0, [], 'thermostat')
        user_id = database.get_user_id_by_device(device_id)
    if user_id != None:
        hvac_schedule_service.publish_hvac_schedule(user_id)
