import uuid
from datetime import datetime, timedelta, timezone

from mock import patch
from sqlalchemy import select, delete

from svc.db.models.user_information_model import DailySumpPumpLevel, Devices, DeviceType, UserInformation
from svc.db.repositories.database_base import DatabaseBase
from svc.models.devices import DeviceInfo
from svc.services.device_monitor_service import check_sump_reporting


@patch('svc.services.device_monitor_service.notify_device_availability')
@patch('svc.services.device_monitor_service.DeviceRepository')
class TestDeviceMonitorIntegration:
    USER_ID = str(uuid.uuid4())

    def setup_method(self):
        with DatabaseBase() as database:
            device_type = database.session.execute(select(DeviceType).where(DeviceType.type == 'sump_pump')).scalars().first()
            database.session.add(UserInformation(id=self.USER_ID, first_name='Jon', last_name='Test'))
            database.session.commit()
            device = Devices(ip_address='1.1.1.1', ip_port=5001, name='sump-monitor-test', api_key='monitor-key',
                             user_id=self.USER_ID, device_type_id=device_type.id, registered=True)
            database.session.add(device)
            database.session.flush()
            self.DEVICE_ID = str(device.id)

    def teardown_method(self):
        with DatabaseBase() as database:
            database.session.execute(delete(DailySumpPumpLevel).where(DailySumpPumpLevel.device_id == self.DEVICE_ID))
            database.session.execute(delete(Devices).where(Devices.id == self.DEVICE_ID))
            database.session.execute(delete(UserInformation).where(UserInformation.id == self.USER_ID))

    def __add_reading(self, age):
        created = datetime.now(timezone.utc).replace(tzinfo=None) - age
        with DatabaseBase() as database:
            database.session.add(DailySumpPumpLevel(device_id=self.DEVICE_ID, distance=30.0, warning_level=0, create_date=created))

    def __arrange(self, mock_device):
        mock_device.return_value.__enter__.return_value.get_device_info.return_value = DeviceInfo(id=self.DEVICE_ID, ip_address='1.1.1.1', ip_port=5001, api_key='monitor-key')

    def test_check_sump_reporting__should_report_online_with_recent_reading(self, mock_device, mock_notify):
        self.__arrange(mock_device)
        self.__add_reading(timedelta(minutes=10))

        check_sump_reporting()

        mock_notify.assert_called_once_with(self.DEVICE_ID, 'Sump Pump', True)

    def test_check_sump_reporting__should_report_offline_with_stale_reading(self, mock_device, mock_notify):
        self.__arrange(mock_device)
        self.__add_reading(timedelta(hours=3))

        check_sump_reporting()

        mock_notify.assert_called_once_with(self.DEVICE_ID, 'Sump Pump', False)
