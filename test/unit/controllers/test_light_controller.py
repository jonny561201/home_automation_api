import pytest
from mock import patch, ANY
from werkzeug.exceptions import BadRequest

from svc.config.settings_state import Settings
from svc.constants.home_automation import Roles
from svc.controllers.light_controller import get_assigned_light_groups, set_assigned_light_groups, set_assigned_light


@patch('svc.controllers.light_controller.AuthClient')
@patch('svc.controllers.light_controller.api_utils')
class TestLightRequest:
    LIGHT_USERNAME = 'fakeUsername'
    LIGHT_PASSWORD = 'fakePassword'
    API_KEY = "fakeApiKey"
    BEARER_TOKEN = "EAK#K$%B$#K#"
    GROUP_ID = '1'
    STATE = False

    def setup_method(self):
        self.REQUEST = {'on': self.STATE, 'groupId': self.GROUP_ID}
        self.SETTINGS = Settings.get_instance()
        self._original_settings = self.SETTINGS._settings
        self.SETTINGS._settings = {'LightApiKey': self.API_KEY}

    def teardown_method(self):
        self.SETTINGS._settings = self._original_settings

    def test_set_assigned_light_groups__should_call_is_jwt_valid(self, mock_api, mock_jwt):
        set_assigned_light_groups(self.BEARER_TOKEN, self.REQUEST)

        mock_jwt.get_instance.return_value.verify_jwt_with_role.assert_called_with(self.BEARER_TOKEN, Roles.LIGHTING)

    def test_set_assigned_light_groups__should_make_api_call_to_set_state(self, mock_api, mock_jwt):
        set_assigned_light_groups(self.BEARER_TOKEN, self.REQUEST)

        mock_api.set_light_groups.assert_called_with(self.API_KEY, self.GROUP_ID, self.STATE, None)

    def test_set_assigned_light_groups__should_make_api_call_to_set_brightness_optionally(self, mock_api, mock_jwt):
        brightness = 255
        self.REQUEST['brightness'] = brightness
        set_assigned_light_groups(self.BEARER_TOKEN, self.REQUEST)

        mock_api.set_light_groups.assert_called_with(ANY, ANY, ANY, brightness)

    def test_set_assigned_light_groups__should_call_api_utils_with_on_property(self, mock_api, mock_jwt):
        set_assigned_light_groups(self.BEARER_TOKEN, self.REQUEST)

        mock_api.set_light_groups.assert_called_with(ANY, ANY, self.STATE, None)

    def test_set_assigned_light_groups__should_raise_bad_request_when_group_id_not_supplied(self, mock_api, mock_jwt):
        request = {'on': False}
        with pytest.raises(BadRequest):
            set_assigned_light_groups(self.BEARER_TOKEN, request)

    def test_set_assigned_light_groups__should_raise_bad_request_when_on_not_supplied(self, mock_api, mock_jwt):
        request = {'groupId': False}
        with pytest.raises(BadRequest):
            set_assigned_light_groups(self.BEARER_TOKEN, request)

    def test_set_assigned_light__should_call_is_jwt_valid(self, mock_api, mock_jwt):
        request_data = {'lightId': '4', 'on': True, 'brightness': 179}
        set_assigned_light(self.BEARER_TOKEN, request_data)

        mock_jwt.get_instance.return_value.verify_jwt_with_role.assert_called_with(self.BEARER_TOKEN, Roles.LIGHTING)

    def test_set_assigned_light__should_make_call_to_set_light_state(self, mock_api, mock_jwt):
        light_id = '2'
        brightness = 65
        request_data = {'lightId': light_id, 'on': True, 'brightness': brightness}
        set_assigned_light(self.BEARER_TOKEN, request_data)

        mock_api.set_light_state.assert_called_with(self.API_KEY, light_id, brightness)

    def test_get_assigned_light_groups__should_call_is_jwt_valid(self, mock_api, mock_jwt):
        get_assigned_light_groups(self.BEARER_TOKEN)

        mock_jwt.get_instance.return_value.verify_jwt_with_role.assert_called_with(self.BEARER_TOKEN, Roles.LIGHTING)

    def test_get_assigned_light_groups__should_make_api_call_to_get_full_state(self, mock_api, mock_jwt):
        get_assigned_light_groups(self.BEARER_TOKEN)

        mock_api.get_light_groups.assert_called_with(self.API_KEY)

    # TODO: test register unassigned light
