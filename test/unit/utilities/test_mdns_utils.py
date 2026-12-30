from mock import patch, MagicMock

from svc.utilities.mdns_utils import MdnsListener


@patch('svc.utilities.mdns_utils.register_thermostat')
@patch('svc.utilities.mdns_utils.register_sump_pump')
@patch('svc.utilities.mdns_utils.register_garage_door')
class TestMdnsListener:
    TYPE = '_http._tcp.local.'
    NAME = 'device._http._tcp.local.'
    IP_ADDRESS = '192.168.0.100'
    PORT = 5001

    def setup_method(self):
        self.listener = MdnsListener()
        self.zc = MagicMock()

    def __arrange(self, service, properties=None):
        info = self.zc.get_service_info.return_value
        info.properties = {b'service': service.encode(), **(properties if properties is not None else {})}
        info.parsed_addresses.return_value = [self.IP_ADDRESS]
        info.port = self.PORT

    def test_add_service__should_register_garage_door(self, mock_garage, mock_sump, mock_thermostat):
        self.__arrange('garage-door', {b'max_nodes': b'2'})

        self.listener.add_service(self.zc, self.TYPE, self.NAME)

        mock_garage.assert_called_once_with('garage-door', self.IP_ADDRESS, self.PORT, 2)

    def test_add_service__should_register_thermostat(self, mock_garage, mock_sump, mock_thermostat):
        self.__arrange('thermostat')

        self.listener.add_service(self.zc, self.TYPE, self.NAME)

        mock_thermostat.assert_called_once_with('thermostat', self.IP_ADDRESS, self.PORT)

    def test_add_service__should_register_sump_pump(self, mock_garage, mock_sump, mock_thermostat):
        self.__arrange('sump-pump', {b'max_nodes': b'0'})

        self.listener.add_service(self.zc, self.TYPE, self.NAME)

        mock_sump.assert_called_once_with('sump-pump', self.IP_ADDRESS, self.PORT, 0)

    def test_add_service__should_ignore_unknown_service(self, mock_garage, mock_sump, mock_thermostat):
        self.__arrange('toaster')

        self.listener.add_service(self.zc, self.TYPE, self.NAME)

        mock_garage.assert_not_called()
        mock_sump.assert_not_called()
        mock_thermostat.assert_not_called()

    def test_add_service__should_ignore_missing_service_info(self, mock_garage, mock_sump, mock_thermostat):
        self.zc.get_service_info.return_value = None

        self.listener.add_service(self.zc, self.TYPE, self.NAME)

        mock_garage.assert_not_called()

    def test_add_service__should_swallow_registration_failure(self, mock_garage, mock_sump, mock_thermostat):
        self.__arrange('garage-door')
        mock_garage.side_effect = Exception('device unreachable')

        self.listener.add_service(self.zc, self.TYPE, self.NAME)

    def test_update_service__should_register_garage_door_at_new_address(self, mock_garage, mock_sump, mock_thermostat):
        self.__arrange('garage-door', {b'max_nodes': b'2'})

        self.listener.update_service(self.zc, self.TYPE, self.NAME)

        mock_garage.assert_called_once_with('garage-door', self.IP_ADDRESS, self.PORT, 2)

    def test_update_service__should_register_thermostat_at_new_address(self, mock_garage, mock_sump, mock_thermostat):
        self.__arrange('thermostat')

        self.listener.update_service(self.zc, self.TYPE, self.NAME)

        mock_thermostat.assert_called_once_with('thermostat', self.IP_ADDRESS, self.PORT)

    def test_update_service__should_swallow_registration_failure(self, mock_garage, mock_sump, mock_thermostat):
        self.__arrange('thermostat')
        mock_thermostat.side_effect = Exception('verification failed')

        self.listener.update_service(self.zc, self.TYPE, self.NAME)
