from svc.db.repositories.device_alert_state_repository import DeviceAlertStateRepository
from svc.db.repositories.device_repository import DeviceRepository
from svc.db.repositories.push_subscription_repository import PushSubscriptionRepository
from svc.utilities.push_notification_utils import send_push_to_subscriptions


def notify_household_for_device(device_id, payload):
    with DeviceRepository() as database:
        owner_id = database.get_user_id_by_device(device_id)
    if owner_id is None:
        return
    with PushSubscriptionRepository() as database:
        subscriptions = database.get_subscriptions_for_household(owner_id)
    if len(subscriptions) == 0:
        return
    send_push_to_subscriptions(subscriptions, payload)


def notify_sump_alert(device_id, alert_level):
    if alert_level is None:
        return
    with DeviceAlertStateRepository() as database:
        if database.get_last_notified(device_id, __SUMP_ALERT_KEY) == str(alert_level):
            return
        database.upsert_last_notified(device_id, __SUMP_ALERT_KEY, str(alert_level))
    if alert_level != __SUMP_WARNING_LEVEL and alert_level != __SUMP_CRITICAL_LEVEL:
        return
    notify_household_for_device(device_id, __build_sump_payload(alert_level))


def notify_garage_alert(device_id, garage_id, door_name, duration):
    alert_key = f'garage:{garage_id}'
    last_notified = duration.isoformat()
    with DeviceAlertStateRepository() as database:
        if database.get_last_notified(device_id, alert_key) == last_notified:
            return
        database.upsert_last_notified(device_id, alert_key, last_notified)
    notify_household_for_device(device_id, __build_garage_payload(garage_id, door_name))


def notify_device_availability(device_id, device_name, is_online):
    with DeviceAlertStateRepository() as database:
        last_notified = database.get_last_notified(device_id, __AVAILABILITY_KEY)
        if is_online and last_notified != __OFFLINE:
            return
        if not is_online and last_notified == __OFFLINE:
            return
        database.upsert_last_notified(device_id, __AVAILABILITY_KEY, __ONLINE if is_online else __OFFLINE)
    notify_household_for_device(device_id, __build_availability_payload(device_id, device_name, is_online))


def __build_sump_payload(alert_level):
    if alert_level == __SUMP_CRITICAL_LEVEL:
        return {'title': 'Sump Pump Alert', 'body': 'Critical water level detected in the sump pit.', 'tag': __SUMP_ALERT_TAG, 'data': {'warningLevel': alert_level}}
    return {'title': 'Sump Pump Warning', 'body': 'Elevated water level detected in the sump pit.', 'tag': __SUMP_ALERT_TAG, 'data': {'warningLevel': alert_level}}


def __build_garage_payload(garage_id, door_name):
    return {'title': 'Garage Door Alert', 'body': f'{door_name} has been open longer than the alert time.', 'tag': f'{__GARAGE_ALERT_TAG}-{garage_id}', 'data': {'garageId': garage_id}}


def __build_availability_payload(device_id, device_name, is_online):
    if is_online:
        return {'title': f'{device_name} Back Online', 'body': f'{device_name} is reporting again.', 'tag': f'{__AVAILABILITY_TAG}-{device_id}', 'data': {'deviceId': device_id}}
    return {'title': f'{device_name} Offline', 'body': f'{device_name} has stopped reporting.', 'tag': f'{__AVAILABILITY_TAG}-{device_id}', 'data': {'deviceId': device_id}}


__SUMP_ALERT_TAG = 'sump-alert'
__SUMP_ALERT_KEY = 'sump:level'
__SUMP_WARNING_LEVEL = 2
__SUMP_CRITICAL_LEVEL = 3
__GARAGE_ALERT_TAG = 'garage-alert'
__AVAILABILITY_TAG = 'device-availability'
__AVAILABILITY_KEY = 'availability'
__ONLINE = 'online'
__OFFLINE = 'offline'
