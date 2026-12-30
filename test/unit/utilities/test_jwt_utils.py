import pytest
from jwt import DecodeError, ExpiredSignatureError, InvalidSignatureError
from mock import patch
from werkzeug.exceptions import Unauthorized, Forbidden

from svc.config.settings_state import Settings
from svc.constants.home_automation import AuthClaims, Roles
from svc.utilities.auth_utils import AuthClient


@patch('svc.utilities.auth_utils.PyJWKClient')
@patch('svc.utilities.auth_utils.jwt')
class TestAuthClient:
    DOMAIN = 'dev-test.us.auth0.com'
    AUDIENCE = 'https://fake.domain.com'
    USER_ID = 'fake_user_id'
    TOKEN = 'IM_A_FAKE_TOKEN'

    def setup_method(self):
        self.SETTINGS = Settings.get_instance()
        self._original_auth = self.SETTINGS.Authority._settings
        self.SETTINGS.Authority._settings = {'Domain': self.DOMAIN, 'Audience': self.AUDIENCE}
        try:
            del AuthClient._instance
        except AttributeError:
            pass

    def teardown_method(self):
        self.SETTINGS.Authority._settings = self._original_auth
        try:
            del AuthClient._instance
        except AttributeError:
            pass

    def test_verify_jwt__should_return_decoded_claims(self, mock_jwt, mock_jwks):
        claims = {'sub': self.USER_ID, 'roles': ['lighting']}
        mock_jwt.decode.return_value = claims
        client = AuthClient.get_instance()

        actual = client.verify_jwt(self.TOKEN)

        assert actual == claims

    def test_verify_jwt__should_call_jwks_client_with_token(self, mock_jwt, mock_jwks):
        client = AuthClient.get_instance()

        client.verify_jwt(self.TOKEN)

        mock_jwks.return_value.get_signing_key_from_jwt.assert_called_once_with(self.TOKEN)

    def test_verify_jwt__should_decode_with_signing_key_and_settings(self, mock_jwt, mock_jwks):
        signing_key = mock_jwks.return_value.get_signing_key_from_jwt.return_value
        client = AuthClient.get_instance()

        client.verify_jwt(self.TOKEN)

        mock_jwt.decode.assert_called_once_with(
            self.TOKEN,
            signing_key.key,
            algorithms=["RS256"],
            audience=self.AUDIENCE,
            issuer=f"https://{self.DOMAIN}/",
        )

    def test_verify_jwt__should_raise_unauthorized_on_invalid_signature(self, mock_jwt, mock_jwks):
        mock_jwt.decode.side_effect = InvalidSignatureError()
        client = AuthClient.get_instance()

        with pytest.raises(Unauthorized):
            client.verify_jwt(self.TOKEN)

    def test_verify_jwt__should_raise_unauthorized_on_expired_token(self, mock_jwt, mock_jwks):
        mock_jwt.decode.side_effect = ExpiredSignatureError()
        client = AuthClient.get_instance()

        with pytest.raises(Unauthorized):
            client.verify_jwt(self.TOKEN)

    def test_verify_jwt__should_raise_unauthorized_on_decode_error(self, mock_jwt, mock_jwks):
        mock_jwt.decode.side_effect = DecodeError()
        client = AuthClient.get_instance()

        with pytest.raises(Unauthorized):
            client.verify_jwt(self.TOKEN)

    def test_verify_jwt__should_raise_unauthorized_on_key_error(self, mock_jwt, mock_jwks):
        mock_jwt.decode.side_effect = KeyError()
        client = AuthClient.get_instance()

        with pytest.raises(Unauthorized):
            client.verify_jwt(self.TOKEN)


@patch.object(AuthClient._decorated, 'verify_jwt')
class TestVerifyJwtWithRole:
    TOKEN = 'IM_A_FAKE_TOKEN'

    def test_verify_jwt_with_role__should_return_claims_when_role_present(self, mock_verify):
        claims = {AuthClaims.ROLES: [Roles.GARAGE_DOOR, Roles.LIGHTING]}
        mock_verify.return_value = claims

        actual = AuthClient._decorated().verify_jwt_with_role(self.TOKEN, Roles.GARAGE_DOOR)

        assert actual == claims

    def test_verify_jwt_with_role__should_verify_token(self, mock_verify):
        mock_verify.return_value = {AuthClaims.ROLES: [Roles.GARAGE_DOOR]}

        AuthClient._decorated().verify_jwt_with_role(self.TOKEN, Roles.GARAGE_DOOR)

        mock_verify.assert_called_once_with(self.TOKEN)

    def test_verify_jwt_with_role__should_raise_forbidden_when_role_missing(self, mock_verify):
        mock_verify.return_value = {AuthClaims.ROLES: [Roles.LIGHTING]}

        with pytest.raises(Forbidden):
            AuthClient._decorated().verify_jwt_with_role(self.TOKEN, Roles.GARAGE_DOOR)

    def test_verify_jwt_with_role__should_raise_forbidden_when_roles_claim_missing(self, mock_verify):
        mock_verify.return_value = {}

        with pytest.raises(Forbidden):
            AuthClient._decorated().verify_jwt_with_role(self.TOKEN, Roles.GARAGE_DOOR)

    def test_verify_jwt_with_role__should_propagate_unauthorized(self, mock_verify):
        mock_verify.side_effect = Unauthorized()

        with pytest.raises(Unauthorized):
            AuthClient._decorated().verify_jwt_with_role(self.TOKEN, Roles.GARAGE_DOOR)
