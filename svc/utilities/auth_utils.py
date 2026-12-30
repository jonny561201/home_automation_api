import jwt
from jwt import PyJWKClient
from werkzeug.exceptions import Unauthorized, Forbidden

from svc.config.settings_state import Settings
from svc.config.singleton import Singleton
from svc.constants.home_automation import AuthClaims


@Singleton
class AuthClient:
    ALGORITHMS = ["RS256"]

    def __init__(self):
        self.settings = Settings.get_instance()
        jwks_url = f"https://{self.settings.Authority.domain}/.well-known/jwks.json"
        self.jwks_client = PyJWKClient(jwks_url)

    def verify_jwt(self, token: str):
        try:
            stripped_token = token.removeprefix('Bearer ')
            signing_key = self.jwks_client.get_signing_key_from_jwt(stripped_token)
            return jwt.decode(
                stripped_token,
                signing_key.key,
                algorithms=self.ALGORITHMS,
                audience=self.settings.Authority.audience,
                issuer=f"https://{self.settings.Authority.domain}/",
            )
        except Exception:
            raise Unauthorized()

    def verify_jwt_with_role(self, token: str, role: str):
        claims = self.verify_jwt(token)
        if role not in claims.get(AuthClaims.ROLES, []):
            raise Forbidden()
        return claims
