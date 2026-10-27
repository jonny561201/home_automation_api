import copy
import logging
import threading
import time
from datetime import datetime, timedelta

from svc.constants.home_automation import Garage
from svc.db.repositories.device_repository import DeviceRepository
from svc.db.repositories.user_repository import UserRepository
from svc.services.garage_event_service import GarageEventBroadcaster
from svc.services.notification_service import notify_garage_alert


def build_user_doors(raw_doors, info, alert_time_minutes):
    return [__augment_door(door, info, alert_time_minutes) for door in raw_doors if door['garageId'] in info.nodes]


def check_doors_open_too_long():
    _, status = GarageEventBroadcaster.get_instance().latest()
    if status is None:
        return
    with DeviceRepository() as database:
        info = database.get_device_info('garage_door')
        owner_id = database.get_user_id_by_device(info.id)
    if owner_id is None:
        return
    with UserRepository() as database:
        preferences = database.get_preferences_by_user(owner_id)
    for door in build_user_doors(copy.deepcopy(status['doors']), info, preferences.garageAlertTime):
        if door['openTooLong']:
            notify_garage_alert(info.id, door['garageId'], door['doorName'], datetime.fromisoformat(door['duration']))


def start_open_door_watcher():
    thread = threading.Thread(target=__watch_open_doors, daemon=True)
    thread.start()


def __watch_open_doors():
    while True:
        try:
            check_doors_open_too_long()
        except Exception as exc:
            logging.warning(f'Open door check failed: {exc}')
        time.sleep(Garage.OPEN_DOOR_CHECK_SECONDS)


def __augment_door(door, info, alert_time_minutes):
    node = info.nodes.get(door['garageId'])
    door['doorName'] = node.name
    door['nodeId'] = node.nodeId
    open_too_long = __is_past_alert_time(door, alert_time_minutes)
    door['isPastAlertTime'] = open_too_long
    door['openTooLong'] = open_too_long
    return door


def __is_past_alert_time(door, alert_time_minutes):
    if not door['isGarageOpen'] or alert_time_minutes <= 0:
        return False
    duration = datetime.fromisoformat(door['duration'])
    return datetime.now(tz=duration.tzinfo) - duration > timedelta(minutes=alert_time_minutes)
