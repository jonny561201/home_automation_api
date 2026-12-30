import json
import uuid

from mock import patch
from requests import Response
from sqlalchemy import delete

from test.integration.integration_helpers import mock_jwks_token
from svc.constants.home_automation import Automation, Roles
from svc.db.models.user_information_model import UserInformation, UserPreference
from svc.db.repositories.database_base import DatabaseBase
from svc.models.devices import DeviceInfo
from svc.manager import create_app


class TestThermostatRoutesIntegration:
    USER_ID = str(uuid.uuid4())

    def setup_method(self):
        self.TOKEN = mock_jwks_token(self.USER_ID)
        self.HEADERS = {'Authorization': self.TOKEN, 'Content-Type': 'application/json'}

        self.USER = UserInformation(id=self.USER_ID, first_name='Jon', last_name='Test')
        self.PREFERENCE = UserPreference(user_id=str(self.USER_ID), city='London', is_fahrenheit=False, is_imperial=False)
        flask_app = create_app()
        self.TEST_CLIENT = flask_app.test_client()
        with DatabaseBase() as database:
            database.session.add(self.USER)
            database.session.add(self.PREFERENCE)

    def teardown_method(self):
        with DatabaseBase() as database:
            database.session.execute(delete(UserPreference).where(UserPreference.user_id == self.USER_ID))
            database.session.execute(delete(UserInformation).where(UserInformation.id == self.USER_ID))

    def test_get_temperature__should_return_unauthorized_error_when_invalid_user(self):
        actual = self.TEST_CLIENT.get('thermostat/temperature')

        assert actual.status_code == 401

    @patch('svc.controllers.thermostat_controller.DeviceRepository')
    @patch('svc.utilities.api_utils.requests')
    def test_get_temperature__should_return_temperature(self, mock_requests, mock_device):
        mock_device.return_value.__enter__.return_value.get_device_info.return_value = DeviceInfo(id='fake-device-id', ip_address='1.1.1.1', ip_port=5003, api_key='fake-api-key')
        mock_requests.get.return_value = self._create_response(content={'currentTemp': 23.125, 'desiredTemp': 22.2, 'mode': Automation.HVAC.MODE.HEATING})

        actual = self.TEST_CLIENT.get(f'thermostat/temperature', headers=self.HEADERS)

        assert actual.status_code == 200
        assert {'currentTemp', 'mode', 'minThermostatTemp', 'maxThermostatTemp', 'isFahrenheit', 'desiredTemp',
                'currentDesiredTemp', 'activeTask', 'nextTask'} == set(json.loads(actual.data))

    def test_set_temperature__should_return_unauthorized_error_when_invalid_user(self):
        actual = self.TEST_CLIENT.post('thermostat/temperature/desired', data='{}', headers={'Content-Type': 'application/json'})

        assert actual.status_code == 401

    @patch('svc.controllers.thermostat_controller.publish')
    def test_set_temperature__should_return_successfully(self, mock_publish):
        request = {'desiredTemp': 23.7, 'mode': Automation.HVAC.MODE.HEATING, 'isFahrenheit': True}

        url = f'thermostat/temperature/desired'
        actual = self.TEST_CLIENT.post(url, data=json.dumps(request), headers=self.HEADERS)

        assert actual.status_code == 200

    def test_get_forecast_data__should_return_unauthorized_error_when_invalid_user(self):
        actual = self.TEST_CLIENT.get('thermostat/forecast')

        assert actual.status_code == 401

    @patch('svc.utilities.api_utils.requests')
    def test_get_forecast_data__should_return_successfully(self, mock_request):
        temp = 13.3
        min_temp = 22.0
        max_temp = 27.3
        first = self._create_response(content={'results': [{'latitude': 23.232, 'longitude': -93.232}]})
        second = self._create_response(content={'daily': {'temperature_2m_min': [min_temp], 'temperature_2m_max': [max_temp]}, 'current_weather': {'temperature': temp}})
        mock_request.get.side_effect = [first, second]

        actual = self.TEST_CLIENT.get(f'thermostat/forecast', headers=self.HEADERS)
        json_actual = json.loads(actual.data)

        assert actual.status_code == 200
        assert json_actual['minTemp'] == min_temp
        assert json_actual['maxTemp'] == max_temp
        assert json_actual['temp'] == temp

    def test_get_temperature__should_return_forbidden_without_thermostat_role(self):
        headers = {'Authorization': mock_jwks_token(self.USER_ID, [Roles.GARAGE_DOOR])}

        actual = self.TEST_CLIENT.get('thermostat/temperature', headers=headers)

        assert actual.status_code == 403

    def test_set_temperature__should_return_forbidden_without_thermostat_role(self):
        headers = {'Authorization': mock_jwks_token(self.USER_ID, []), 'Content-Type': 'application/json'}
        request = {'desiredTemp': 23.7, 'mode': Automation.HVAC.MODE.HEATING, 'isFahrenheit': True}

        actual = self.TEST_CLIENT.post('thermostat/temperature/desired', data=json.dumps(request), headers=headers)

        assert actual.status_code == 403

    @patch('svc.utilities.api_utils.requests')
    def test_get_forecast_data__should_not_require_thermostat_role(self, mock_request):
        headers = {'Authorization': mock_jwks_token(self.USER_ID, [])}
        first = self._create_response(content={'results': [{'latitude': 23.232, 'longitude': -93.232}]})
        second = self._create_response(content={'daily': {'temperature_2m_min': [22.0], 'temperature_2m_max': [27.3]}, 'current_weather': {'temperature': 13.3}})
        mock_request.get.side_effect = [first, second]

        actual = self.TEST_CLIENT.get('thermostat/forecast', headers=headers)

        assert actual.status_code == 200

    @staticmethod
    def _create_response(status=200, content={}):
        response = Response()
        response.status_code = status
        response._content = json.dumps(content).encode()
        return response
