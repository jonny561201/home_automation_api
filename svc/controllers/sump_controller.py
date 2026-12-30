from werkzeug.exceptions import Unauthorized

from svc.db.repositories.device_repository import DeviceRepository
from svc.db.repositories.user_repository import UserRepository
from svc.constants.home_automation import AuthClaims, Roles
from svc.db.repositories.sump_repository import SumpRepository
from svc.models.sump import SumpLevel, SumpReading, SumpReadings, SumpDailyReading, SumpDailyReadings
from svc.services.notification_service import notify_sump_alert
from svc.utilities.conversion_utils import convert_to_imperial
from svc.utilities.auth_utils import AuthClient


def get_sump_level(bearer_token: str):
    claims = AuthClient.get_instance().verify_jwt_with_role(bearer_token, Roles.SUMP_PUMP)
    user_id = claims[AuthClaims.USER_ID]
    with SumpRepository() as database:
        device_id = database.get_sump_device_id_by_user(user_id)
        current = database.get_current_sump_level_by_device(device_id)
        average = database.get_average_sump_level_by_device(device_id)
        current_depth = float(current.distance)
        average_depth = float(average.distance) if average != None else None
        warning_level = current.warning_level
        latest_date = average.create_day if average != None else None
    with UserRepository() as database:
        preferences = database.get_preferences_by_user(user_id)

        is_imperial = preferences.measureUnit == 'imperial'
        return SumpLevel(
            currentDepth=convert_to_imperial(current_depth, is_imperial),
            averageDepth=convert_to_imperial(average_depth, is_imperial) if average_depth != None else None,
            depthUnit='in' if is_imperial else 'cm',
            warningLevel=warning_level,
            latest_date=latest_date,
            trend=__compute_trend(current_depth, average_depth)
        )


def get_depth_history(bearer_token):
    claims = AuthClient.get_instance().verify_jwt_with_role(bearer_token, Roles.SUMP_PUMP)
    user_id = claims[AuthClaims.USER_ID]
    with SumpRepository() as database:
        device_id = database.get_sump_device_id_by_user(user_id)
        readings = database.get_daily_readings_by_device(device_id)
        return SumpReadings(readings=[SumpReading(depth=float(r.distance), dateTime=r.create_date) for r in readings])


def get_daily_averages(bearer_token, days):
    claims = AuthClient.get_instance().verify_jwt_with_role(bearer_token, Roles.SUMP_PUMP)
    user_id = claims[AuthClaims.USER_ID]
    with SumpRepository() as database:
        device_id = database.get_sump_device_id_by_user(user_id)
        readings = database.get_average_readings_by_device(device_id, days)
        return SumpDailyReadings(readings=[SumpDailyReading(depth=float(r.distance), date=r.create_day) for r in readings])


def save_current_level(api_key: str, request_data: dict):
    with DeviceRepository() as database:
        device_id = database.get_device_id_by_api_key(api_key)
    if api_key is None or device_id is None:
        raise Unauthorized()
    with SumpRepository() as database:
        database.insert_current_sump_level(device_id, request_data)
    notify_sump_alert(device_id, request_data.get('alert_level'))


def save_average_level(api_key: str, request_data: dict):
    with DeviceRepository() as database:
        device_id = database.get_device_id_by_api_key(api_key)
    if api_key is None or device_id is None:
        raise Unauthorized()
    with SumpRepository() as database:
        database.insert_average_sump_level(device_id, request_data)


def __compute_trend(current_depth, average_depth):
    if average_depth is None:
        return 'stable'
    if current_depth < average_depth:
        return 'rising'
    if current_depth > average_depth:
        return 'falling'
    return 'stable'
