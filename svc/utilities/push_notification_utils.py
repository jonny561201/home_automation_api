import json
import logging

from pywebpush import WebPushException, webpush

from svc.config.settings_state import Settings
from svc.constants.home_automation import Push, Time
from svc.db.repositories.push_subscription_repository import PushSubscriptionRepository


def send_push_to_subscriptions(subscriptions, payload):
    settings = Settings.get_instance()
    private_key = settings.vapid_private_key
    claims = {'sub': settings.vapid_subject}
    body = json.dumps(payload)
    return [__send_or_cleanup(subscription, body, private_key, claims) for subscription in subscriptions]


def __send_or_cleanup(subscription, body, private_key, claims):
    info = {'endpoint': subscription.endpoint, 'keys': {'p256dh': subscription.p256dh_key, 'auth': subscription.auth_key}}
    try:
        response = webpush(subscription_info=info, data=body, vapid_private_key=private_key, vapid_claims=dict(claims),
                           ttl=Push.TTL_SECONDS, timeout=Time.FIVE_SECONDS)
        return {'endpoint': subscription.endpoint, 'status': response.status_code}
    except WebPushException as exc:
        status = exc.response.status_code if exc.response is not None else None
        if status == 404 or status == 410:
            with PushSubscriptionRepository() as database:
                database.delete_subscription_by_endpoint(subscription.endpoint)
        logging.warning(f'Failed to deliver push notification: {str(exc)}')
        return {'endpoint': subscription.endpoint, 'status': status, 'error': str(exc)}
    except Exception as exc:
        logging.warning(f'Failed to deliver push notification: {str(exc)}')
        return {'endpoint': subscription.endpoint, 'status': None, 'error': str(exc)}
