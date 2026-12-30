import json
import socket

import requests
from werkzeug.exceptions import FailedDependency, BadRequest, Unauthorized

from svc.config.settings_state import Settings
from svc.constants.home_automation import Garage, Time
from svc.utilities.string_utils import generate_password


def get_host_ip():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]


def get_city_coordinates(city, state=None):
    args = {'name': city, 'count': 1, 'country': 'US', 'admin1': state}
    base_url = Settings.get_instance().BaseUrls.weather
    response = requests.get(f'https://geocoding-{base_url}/search', params=args, timeout=5)
    __validate_response(response)
    return response.json()


def get_census_reverse_geocode(latitude, longitude):
    args = {
        'x': longitude,
        'y': latitude,
        'benchmark': 'Public_AR_Current',
        'vintage': 'Current_Current',
        'format': 'json',
    }
    response = requests.get('https://geocoding.geo.census.gov/geocoder/geographies/coordinates', params=args, timeout=5)
    __validate_response(response)
    return response.json()


def get_forecast_by_coords(lat, lon, unit):
    args = {
        'latitude': lat,
        'longitude': lon,
        'current_weather': True,
        'temperature_unit': unit,
        'daily': 'temperature_2m_max,temperature_2m_min,weathercode',
        'forecast_days': 1,
        'timezone': 'auto'
    }
    base_url = Settings.get_instance().BaseUrls.weather
    response = requests.get(f'https://{base_url}/forecast', params=args, timeout=5)
    __validate_response(response)
    return response.json()


def get_extended_forecast_by_coords(lat, lon, unit, days):
    args = {
        'latitude': lat,
        'longitude': lon,
        'temperature_unit': unit,
        'daily': 'temperature_2m_max,temperature_2m_min,weathercode',
        'forecast_days': days,
        'timezone': 'auto'
    }
    base_url = Settings.get_instance().BaseUrls.weather
    response = requests.get(f'https://{base_url}/forecast', params=args, timeout=5)
    __validate_response(response)
    return response.json()


def get_all_garage_doors_status(api_key, base_url):
    header = {'X-API-Key': api_key}
    try:
        response = requests.get(f'{base_url}/garageDoor/status', headers=header, timeout=5)
    except Exception:
        raise FailedDependency()
    __validate_device_response(response)
    return response.json()


def is_device_healthy(base_url):
    try:
        response = requests.get(f'{base_url}/health', timeout=Time.FIVE_SECONDS)
    except Exception:
        return False
    return response.status_code == 200


def get_thermostat_status(api_key, base_url):
    header = {'X-API-Key': api_key}
    try:
        response = requests.get(f'{base_url}/thermostat/status', headers=header, timeout=5)
    except Exception:
        raise FailedDependency()
    __validate_device_response(response)
    return response.json()


def stream_garage_door_events(api_key, base_url):
    header = {'X-API-Key': api_key}
    with requests.get(f'{base_url}/garageDoor/events', headers=header, stream=True, timeout=(Time.FIVE_SECONDS, Garage.STREAM_READ_TIMEOUT_SECONDS)) as response:
        __validate_device_response(response)
        for line in response.iter_lines(decode_unicode=True):
            if line.startswith(__SSE_DATA_PREFIX):
                yield json.loads(line[len(__SSE_DATA_PREFIX):])


def cancel_garage_schedule(api_key, base_url, garage_id):
    header = {'X-API-Key': api_key}
    try:
        response = requests.delete(f'{base_url}/garageDoor/{garage_id}/schedule', headers=header, timeout=5)
    except Exception:
        raise FailedDependency()
    __validate_device_response(response)


def register_home_automation_device(ip, port, body=None):
    try:
        response = requests.post(f'http://{ip}:{port}/register', timeout=5, json=body)
    except Exception:
        raise FailedDependency()
    __validate_response(response)
    if len(response.content) > 0:
        return response.json()
    return None


def get_light_groups(api_key):
    base_url = Settings.get_instance().BaseUrls.lights
    try:
        response = requests.get(f'{base_url}/groups', headers={'LightApiKey': api_key}, timeout=5)
    except Exception:
        raise FailedDependency()
    __validate_response(response)
    return response.json()


def set_light_groups(api_key, group_id, on, brightness):
    base_url = Settings.get_instance().BaseUrls.lights
    state = False if brightness == 0 else on
    request = {'groupId': group_id, 'on': state}
    if brightness != 0 and brightness is not None:
        request['brightness'] = brightness

    try:
        response = requests.post(f'{base_url}/group/state', json=request, headers={'LightApiKey': api_key}, timeout=5)
    except Exception:
        raise FailedDependency()
    __validate_response(response)


def set_light_state(api_key, light_id, brightness):
    base_url = Settings.get_instance().BaseUrls.lights

    request = {'lightId': light_id, 'on': False if brightness == 0 else True, 'brightness': brightness}
    try:
        response = requests.post(f'{base_url}/light/state', json=request, headers={'LightApiKey': api_key}, timeout=5)
    except Exception:
        raise FailedDependency()
    __validate_response(response)


def get_unregistered_lights(api_key):
    base_url = Settings.get_instance().BaseUrls.lights

    try:
        response = requests.get(f'{base_url}/unregistered', headers={'LightApiKey': api_key}, timeout=5)
    except Exception:
        raise FailedDependency()
    __validate_response(response)
    return response.json()


def assign_light_group(api_key, group_id, light_id, name, switch_type):
    base_url = Settings.get_instance().BaseUrls.lights

    request = {'name': name, 'groupId': group_id, 'lightId': light_id, 'switchTypeId': switch_type}
    try:
        response = requests.post(f'{base_url}/group/assign', json=request, headers={'LightApiKey': api_key}, timeout=5)
    except Exception:
        raise FailedDependency()
    __validate_response(response)


def exchange_auth0_code(code, code_verifier, redirect_uri):
    settings = Settings.get_instance()
    authority = settings.Authority
    request = {
        'grant_type': 'authorization_code',
        'client_id': authority.client_id,
        'client_secret': authority.client_secret,
        'code': code,
        'code_verifier': code_verifier,
        'redirect_uri': redirect_uri,
    }
    response = requests.post(f'https://{authority.domain}/oauth/token', json=request, timeout=5)
    __validate_response(response)

    return response.json()


def create_auth0_user(email):
    token = __get_management_token()
    authority = Settings.get_instance().Authority
    password = generate_password(24)
    request = {
        'email': email,
        'password': password,
        'email_verified': False,
        'connection': 'Username-Password-Authentication',
    }
    headers = {'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'}
    response = requests.post(f'https://{authority.domain}/api/v2/users', json=request, headers=headers, timeout=5)
    __validate_response(response)
    return response.json()['user_id']


def assign_auth0_roles(auth0_id, role_ids):
    token = __get_management_token()
    authority = Settings.get_instance().Authority
    headers = {'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'}
    request = {'roles': role_ids}
    response = requests.post(f'https://{authority.domain}/api/v2/users/{auth0_id}/roles', json=request, headers=headers, timeout=5)
    __validate_response(response)


def send_auth0_password_reset(email):
    authority = Settings.get_instance().Authority
    request = {
        'client_id': authority.client_id,
        'email': email,
        'connection': 'Username-Password-Authentication',
    }
    response = requests.post(f'https://{authority.domain}/dbconnections/change_password', json=request, timeout=5)
    __validate_response(response)


def __get_management_token():
    authority = Settings.get_instance().Authority
    request = {
        'grant_type': 'client_credentials',
        'client_id': authority.client_id,
        'client_secret': authority.client_secret,
        'audience': f'https://{authority.domain}/api/v2/',
    }
    response = requests.post(f'https://{authority.domain}/oauth/token', json=request, timeout=5)
    __validate_response(response)
    return response.json()['access_token']


def __validate_response(response):
    if response.status_code == 401:
        raise Unauthorized()
    if response.status_code > 299:
        raise FailedDependency()


def __validate_device_response(response):
    if response.status_code > 299:
        raise BadRequest(description='Device returned a failure')


__SSE_DATA_PREFIX = 'data: '
