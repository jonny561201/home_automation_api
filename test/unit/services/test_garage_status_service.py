import uuid
from datetime import datetime

from mock import patch

from svc.models.app import Preference
from svc.models.devices import DeviceInfo, NodeInfo
from svc.services.garage_status_service import build_user_doors, check_doors_open_too_long, start_open_door_watcher


class TestBuildUserDoors:
    GARAGE_ID = '3'
    OTHER_GARAGE_ID = '99'
    DEVICE_ID = 'fake-device-id'
    IP_ADDRESS = '1.1.1.1'
    IP_PORT = 5000
    API_KEY = 'fake-api-key'
    DOOR_NAME = 'Left Garage'
    ALERT_TIME_MINUTES = 5

    def setup_method(self):
        self.NODE_ID = str(uuid.uuid4())
        self.DEVICE_INFO = DeviceInfo(id=self.DEVICE_ID, ip_address=self.IP_ADDRESS, ip_port=self.IP_PORT, api_key=self.API_KEY,
                                      nodes={self.GARAGE_ID: NodeInfo(name=self.DOOR_NAME, nodeId=self.NODE_ID)})

    def test_build_user_doors__should_keep_only_doors_in_user_nodes(self):
        doors = [
            {'garageId': self.GARAGE_ID, 'isGarageOpen': False, 'duration': '2025-01-01T00:00:00'},
            {'garageId': self.OTHER_GARAGE_ID, 'isGarageOpen': False, 'duration': '2025-01-01T00:00:00'},
        ]

        actual = build_user_doors(doors, self.DEVICE_INFO, self.ALERT_TIME_MINUTES)

        assert len(actual) == 1
        assert actual[0]['garageId'] == self.GARAGE_ID

    def test_build_user_doors__should_populate_door_name_and_node_id_from_device_info(self):
        doors = [{'garageId': self.GARAGE_ID, 'isGarageOpen': False, 'duration': '2025-01-01T00:00:00'}]

        actual = build_user_doors(doors, self.DEVICE_INFO, self.ALERT_TIME_MINUTES)

        assert actual[0]['doorName'] == self.DOOR_NAME
        assert actual[0]['nodeId'] == self.NODE_ID

    def test_build_user_doors__should_flag_open_door_past_alert_time(self):
        doors = [{'garageId': self.GARAGE_ID, 'isGarageOpen': True, 'duration': '2025-01-01T00:00:00'}]

        actual = build_user_doors(doors, self.DEVICE_INFO, self.ALERT_TIME_MINUTES)

        assert actual[0]['isPastAlertTime'] is True
        assert actual[0]['openTooLong'] is True

    def test_build_user_doors__should_not_flag_when_door_closed(self):
        doors = [{'garageId': self.GARAGE_ID, 'isGarageOpen': False, 'duration': '2025-01-01T00:00:00'}]

        actual = build_user_doors(doors, self.DEVICE_INFO, self.ALERT_TIME_MINUTES)

        assert actual[0]['isPastAlertTime'] is False
        assert actual[0]['openTooLong'] is False

    def test_build_user_doors__should_not_flag_when_alert_time_zero(self):
        doors = [{'garageId': self.GARAGE_ID, 'isGarageOpen': True, 'duration': '2025-01-01T00:00:00'}]

        actual = build_user_doors(doors, self.DEVICE_INFO, 0)

        assert actual[0]['isPastAlertTime'] is False
        assert actual[0]['openTooLong'] is False


@patch('svc.services.garage_status_service.notify_garage_alert')
@patch('svc.services.garage_status_service.UserRepository')
@patch('svc.services.garage_status_service.DeviceRepository')
@patch('svc.services.garage_status_service.GarageEventBroadcaster')
class TestCheckDoorsOpenTooLong:
    GARAGE_ID = '3'
    DEVICE_ID = 'fake-device-id'
    OWNER_ID = 'owner-1234'
    DOOR_NAME = 'Left Garage'
    OPENED = '2025-01-01T00:00:00'

    def setup_method(self):
        self.DEVICE_INFO = DeviceInfo(id=self.DEVICE_ID, ip_address='1.1.1.1', ip_port=5001, api_key='fake-api-key',
                                      nodes={self.GARAGE_ID: NodeInfo(name=self.DOOR_NAME, nodeId=str(uuid.uuid4()))})
        self.PREFERENCE = Preference(city='Des Moines', tempUnit='fahrenheit', measureUnit='imperial', garageAlertTime=5)
        self.STATUS = {'coordinates': {'latitude': 1.0, 'longitude': 2.0}, 'doors': [{'garageId': self.GARAGE_ID, 'isGarageOpen': True, 'duration': self.OPENED}]}

    def __arrange(self, mock_broadcaster, mock_device, mock_user, status, owner_id=OWNER_ID):
        mock_broadcaster.get_instance.return_value.latest.return_value = (1, status)
        mock_device.return_value.__enter__.return_value.get_device_info.return_value = self.DEVICE_INFO
        mock_device.return_value.__enter__.return_value.get_user_id_by_device.return_value = owner_id
        mock_user.return_value.__enter__.return_value.get_preferences_by_user.return_value = self.PREFERENCE

    def test_check_doors_open_too_long__should_notify_when_door_open_past_owner_alert_time(self, mock_broadcaster, mock_device, mock_user, mock_notify):
        self.__arrange(mock_broadcaster, mock_device, mock_user, self.STATUS)

        check_doors_open_too_long()

        mock_user.return_value.__enter__.return_value.get_preferences_by_user.assert_called_with(self.OWNER_ID)
        mock_notify.assert_called_once_with(self.DEVICE_ID, self.GARAGE_ID, self.DOOR_NAME, datetime.fromisoformat(self.OPENED))

    def test_check_doors_open_too_long__should_not_notify_when_door_closed(self, mock_broadcaster, mock_device, mock_user, mock_notify):
        self.STATUS['doors'][0]['isGarageOpen'] = False
        self.__arrange(mock_broadcaster, mock_device, mock_user, self.STATUS)

        check_doors_open_too_long()

        mock_notify.assert_not_called()

    def test_check_doors_open_too_long__should_do_nothing_when_no_garage_status_yet(self, mock_broadcaster, mock_device, mock_user, mock_notify):
        self.__arrange(mock_broadcaster, mock_device, mock_user, None)

        check_doors_open_too_long()

        mock_device.assert_not_called()
        mock_notify.assert_not_called()

    def test_check_doors_open_too_long__should_do_nothing_when_garage_has_no_owner(self, mock_broadcaster, mock_device, mock_user, mock_notify):
        self.__arrange(mock_broadcaster, mock_device, mock_user, self.STATUS, owner_id=None)

        check_doors_open_too_long()

        mock_user.assert_not_called()
        mock_notify.assert_not_called()

    def test_check_doors_open_too_long__should_not_modify_shared_status(self, mock_broadcaster, mock_device, mock_user, mock_notify):
        self.__arrange(mock_broadcaster, mock_device, mock_user, self.STATUS)

        check_doors_open_too_long()

        assert self.STATUS['doors'][0] == {'garageId': self.GARAGE_ID, 'isGarageOpen': True, 'duration': self.OPENED}


@patch('svc.services.garage_status_service.threading.Thread')
def test_start_open_door_watcher__should_start_daemon_thread(mock_thread):
    start_open_door_watcher()

    assert mock_thread.call_args.kwargs['daemon'] is True
    mock_thread.return_value.start.assert_called_once()
