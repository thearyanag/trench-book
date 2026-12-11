"""Small bounded identity lookups for the source form, using existing collectors."""
import json
from pathlib import Path
from urllib.parse import quote

from .access import credentials, RetryLater
from .identity import profile_reference, public_pump_profile, solana_address
from .social import SOCIAL_GATES, SocialClient, fomo_data, atomic_json
from .fomo_session import FomoSession
from .artwork import cached_image_url, cache_one, artwork_lock


def preview_profile(root, kind, value):
    root = Path(root)
    if kind == 'wallet':
        value = value.strip() if isinstance(value, str) else ''
        if not solana_address(value):
            raise ValueError('Use a valid Solana wallet address.')
        return {'kind': kind, 'label': value[:4] + '…' + value[-4:], 'value': value}
    if kind not in ('pump', 'fomo'):
        raise ValueError('Choose a wallet, Pump or Fomo profile.')
    identity = profile_reference(value, kind)
    if kind == 'pump':
        def reserve():
            gate=SOCIAL_GATES['pump']
            if gate.wait(lambda:gate.cooldown()>30) is None:
                raise RetryLater('pump-web',429,gate.cooldown())
        profile = public_pump_profile(identity, root / '.cache/pump-profiles',reserve=reserve)
        if not profile.get('username'):
            client = SocialClient('pump', root / '.cache/pump', 3, False,
                                  headers=credentials('pump', root / '.env.local'),rate_gate=SOCIAL_GATES['pump'])
            body = client.get('/users/' + profile['userId'])
            profile = body.get('data', body)
        return {'kind': kind, 'label': '@' + (profile.get('username') or identity), 'value': value}
    client = SocialClient('fomo', root / '.cache/fomo', 3, False,
                          headers=credentials('fomo', root / '.env.local'), session=FomoSession(root / '.env.local'),rate_gate=SOCIAL_GATES['fomo'])
    profile = fomo_data(client, '/v2/users/userHandle/' + quote(identity, safe=''))
    if not profile.get('id') or profile.get('userHandle', '').casefold() != identity.casefold():
        raise ValueError('This Fomo profile could not be found.')
    result = {'kind': kind, 'label': '@' + profile['userHandle'], 'value': value}
    folder = root / 'web/assets/profiles'
    manifest_path = folder / 'manifest.json'
    with artwork_lock(root/'web'):
        manifest = json.loads(manifest_path.read_text()) if manifest_path.is_file() else {}
        key = 'fomo:' + profile['id']
        image = cached_image_url(manifest.get(key, {}), folder, '/assets/profiles/')
        if not image and profile.get('profilePictureLink'):
            _, record, _ = cache_one((key, profile['profilePictureLink']), folder,
                                    {'prod-fomo-profile-pics.s3.amazonaws.com'})
            if record:
                manifest[key] = record
                atomic_json(manifest_path, manifest)
                image = cached_image_url(record, folder, '/assets/profiles/')
    if image:
        result['avatarUrl'] = image
    return result
