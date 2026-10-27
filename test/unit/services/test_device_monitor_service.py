from datetime import datetime, timedelta, timezone

from mock import MagicMock, patch

from svc.models.devices import DeviceInfo
from svc.services.device_monitor_service import DeviceHealth, check_device_health, check_sump_reporting, start_device_monitor


@patch('svc.services.device_monitor_service.time')
class TestDeviceHealth:
    DEVICE_ID = 'device-1234'

    def test_seconds_since_seen__should_start_grace_period_on_first_check(self, mock_time):
        mock_time.monotonic.side_effect = [100.0, 100.0]
        health = DeviceHealth._decorated()

        assert health.seconds_since_seen(self.DEVICE_ID) == 0.0

    def test_seconds_since_seen__should_measure_from_last_success(self, mock_time):
        mock_time.monotonic.side_effect = [100.0, 1000.0]
        health = DeviceHealth._decorated()
        health.record_success(self.DEVICE_ID)

        assert health.seconds_since_seen(self.DEVICE_ID) == 900.0


@patch('svc.services.device_monitor_service.notify_device_availability')
@patch('svc.services.device_monitor_service.SumpRepository')
@patch('svc.services.device_monitor_service.DeviceRepository')
class TestCheckSumpReporting:
    DEVICE_INFO = DeviceInfo(id='sump-1', ip_address='1.1.1.1', ip_port=5000, api_key='fake-api-key')

    def __arrange(self, mock_device, mock_sump, reading_age):
        mock_device.return_value.__enter__.return_value.get_device_info.return_value = self.DEVICE_INFO
        created = datetime.now(timezone.utc).replace(tzinfo=None) - reading_age
        mock_sump.return_value.__enter__.return_value.get_current_sump_level_by_device.return_value = MagicMock(create_date=created)

    def test_check_sump_reporting__should_report_online_when_reading_is_recent(self, mock_device, mock_sump, mock_notify):
        self.__arrange(mock_device, mock_sump, timedelta(minutes=30))

        check_sump_reporting()

        mock_device.return_value.__enter__.return_value.get_device_info.assert_called_with('sump_pump')
        mock_notify.assert_called_once_with('sump-1', 'Sump Pump', True)

    def test_check_sump_reporting__should_report_offline_when_no_reading_for_two_hours(self, mock_device, mock_sump, mock_notify):
        self.__arrange(mock_device, mock_sump, timedelta(hours=2, minutes=1))

        check_sump_reporting()

        mock_notify.assert_called_once_with('sump-1', 'Sump Pump', False)


@patch('svc.services.device_monitor_service.notify_device_availability')
@patch('svc.services.device_monitor_service.DeviceHealth')
@patch('svc.services.device_monitor_service.api_utils')
@patch('svc.services.device_monitor_service.DeviceRepository')
class TestCheckDeviceHealth:
    DEVICE_INFO = DeviceInfo(id='thermostat-1', ip_address='1.1.1.1', ip_port=5003, api_key='fake-api-key')

    def __arrange(self, mock_device, mock_api, mock_health, healthy, seconds_since_seen):
        mock_device.return_value.__enter__.return_value.get_device_info.return_value = self.DEVICE_INFO
        mock_api.is_device_healthy.return_value = healthy
        mock_health.get_instance.return_value.seconds_since_seen.return_value = seconds_since_seen

    def test_check_device_health__should_probe_registered_device(self, mock_device, mock_api, mock_health, mock_notify):
        self.__arrange(mock_device, mock_api, mock_health, True, 0)

        check_device_health('thermostat', 'Thermostat')

        mock_device.return_value.__enter__.return_value.get_device_info.assert_called_with('thermostat')
        mock_api.is_device_healthy.assert_called_with('http://1.1.1.1:5003')

    def test_check_device_health__should_record_success_and_report_online_when_healthy(self, mock_device, mock_api, mock_health, mock_notify):
        self.__arrange(mock_device, mock_api, mock_health, True, 0)

        check_device_health('thermostat', 'Thermostat')

        mock_health.get_instance.return_value.record_success.assert_called_with('thermostat-1')
        mock_notify.assert_called_once_with('thermostat-1', 'Thermostat', True)

    def test_check_device_health__should_stay_online_during_short_outage(self, mock_device, mock_api, mock_health, mock_notify):
        self.__arrange(mock_device, mock_api, mock_health, False, 300)

        check_device_health('thermostat', 'Thermostat')

        mock_health.get_instance.return_value.record_success.assert_not_called()
        mock_notify.assert_called_once_with('thermostat-1', 'Thermostat', True)

    def test_check_device_health__should_report_offline_after_fifteen_minutes_without_response(self, mock_device, mock_api, mock_health, mock_notify):
        self.__arrange(mock_device, mock_api, mock_health, False, 901)

        check_device_health('thermostat', 'Thermostat')

        mock_notify.assert_called_once_with('thermostat-1', 'Thermostat', False)


@patch('svc.services.device_monitor_service.threading.Thread')
def test_start_device_monitor__should_start_daemon_thread(mock_thread):
    start_device_monitor()

    assert mock_thread.call_args.kwargs['daemon'] is True
    mock_thread.return_value.start.assert_called_once()
