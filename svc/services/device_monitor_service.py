import logging
import threading
import time
from datetime import datetime, timedelta, timezone

from werkzeug.exceptions import NotFound

from svc.config.singleton import Singleton
from svc.constants.home_automation import Monitor
from svc.db.repositories.device_repository import DeviceRepository
from svc.db.repositories.sump_repository import SumpRepository
from svc.services.garage_status_service import check_doors_open_too_long
from svc.services.notification_service import notify_device_availability
from svc.utilities import api_utils


@Singleton
class DeviceHealth:
    def __init__(self):
        self._last_seen = {}

    def record_success(self, device_id):
        self._last_seen[device_id] = time.monotonic()

    def seconds_since_seen(self, device_id):
        if device_id not in self._last_seen:
            self._last_seen[device_id] = time.monotonic()
        return time.monotonic() - self._last_seen[device_id]


def start_device_monitor():
    thread = threading.Thread(target=__monitor_devices, daemon=True)
    thread.start()


def check_sump_reporting():
    with DeviceRepository() as database:
        info = database.get_device_info('sump_pump')
    with SumpRepository() as database:
        last_reading = database.get_current_sump_level_by_device(info.id).create_date
    age = datetime.now(timezone.utc).replace(tzinfo=None) - last_reading
    notify_device_availability(info.id, 'Sump Pump', age <= timedelta(seconds=Monitor.SUMP_SILENCE_SECONDS))


def check_device_health(device_type, device_name):
    with DeviceRepository() as database:
        info = database.get_device_info(device_type)
    health = DeviceHealth.get_instance()
    if api_utils.is_device_healthy(info.base_url):
        health.record_success(info.id)
    notify_device_availability(info.id, device_name, health.seconds_since_seen(info.id) <= Monitor.OFFLINE_AFTER_SECONDS)


def __monitor_devices():
    while True:
        __run_check(check_doors_open_too_long)
        __run_check(check_sump_reporting)
        __run_check(check_device_health, 'garage_door', 'Garage Door')
        __run_check(check_device_health, 'thermostat', 'Thermostat')
        time.sleep(Monitor.CHECK_INTERVAL_SECONDS)


def __run_check(check, *args):
    try:
        check(*args)
    except NotFound:
        pass
    except Exception as exc:
        logging.warning(f'Device monitor check failed: {exc}')
