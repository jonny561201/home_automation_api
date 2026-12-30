class Mime:
    JSON = 'application/json'
    EVENT_STREAM = 'text/event-stream'

class Mode:
    BLOWER = 'blower'
    COOLING = 'cooling'
    HEATING = 'heating'
    TURN_OFF = 'off'
    AUTO = 'auto'


class Hvac:
    MODE = Mode
    QUEUE = 'home-automation-hvac'


class Garage:
    QUEUE = 'home-automation-garage'
    MESSAGE_TTL_SECONDS = 30
    STREAM_HEARTBEAT_SECONDS = 20
    STREAM_READ_TIMEOUT_SECONDS = 60
    STREAM_RECONNECT_SECONDS = 5


class Push:
    TTL_SECONDS = 43200


class Monitor:
    CHECK_INTERVAL_SECONDS = 60
    OFFLINE_AFTER_SECONDS = 900
    SUMP_SILENCE_SECONDS = 7200


class Time:
    FIVE_SECONDS = 5


class AuthClaims:
    ROLES = 'https://soaringleafsolutions.com/roles'
    USER_ID = 'https://soaringleafsolutions.com/user_id'
    AUTH0_ID = 'sub'


class Roles:
    GARAGE_DOOR = 'garage_door'
    THERMOSTAT = 'thermostat'
    LIGHTING = 'lighting'
    SUMP_PUMP = 'sump_pump'


class Automation:
    HVAC = Hvac
    GARAGE = Garage
