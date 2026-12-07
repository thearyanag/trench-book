"""Strict public input parsing and verified Pump profile-link resolution."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import quote, urlsplit
from urllib.request import Request, build_opener

from .ingest import FetchError, NoRedirect
from .social import HANDLE, UUID, atomic_json

ALPHABET='123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'


def solana_address(value):
    if not isinstance(value,str) or not 32<=len(value)<=44 or any(c not in ALPHABET for c in value):
        return False
    n=0
    for c in value:n=n*58+ALPHABET.index(c)
    return (n.bit_length()+7)//8+len(value)-len(value.lstrip('1'))==32


def profile_reference(value, platform):
    if not isinstance(value,str) or not value.strip() or len(value)>300:
        raise ValueError(f'Provide a {platform.title()} profile link or identifier')
    value=value.strip()
    if '://' in value:
        url=urlsplit(value)
        allowed={'pump.fun','www.pump.fun'} if platform=='pump' else {'fomo.family','www.fomo.family'}
        if (url.scheme!='https' or url.hostname not in allowed or url.username or url.password or url.port
                or not re.fullmatch(r'/profile/[^/]+/?',url.path)):
            raise ValueError(f'Use a public {platform.title()} profile URL')
        value=url.path.rstrip('/').split('/')[-1]
    value=value.removeprefix('@')
    if not HANDLE.fullmatch(value) and not (platform=='pump' and UUID.fullmatch(value)):
        raise ValueError(f'Invalid {platform.title()} profile identifier')
    return value


def public_pump_profile(identifier, cache, refresh=False, reserve=None, opener=None):
    """Read a bounded public page; parse JSON data, never execute page scripts."""
    identity=profile_reference(identifier,'pump')
    if UUID.fullmatch(identity):
        return {'userId':identity.lower(),'resolution':'supplied-profile-uuid'}
    target=Path(cache)/(hashlib.sha256(identity.casefold().encode()).hexdigest()+'.json')
    if target.is_file() and not refresh:
        record=json.loads(target.read_text())
        if record.get('identifier')==identity.casefold():
            record['cacheHit']=True;return record
    if reserve:reserve()
    url='https://pump.fun/profile/'+quote(identity,safe='')
    request=Request(url,headers={'Accept':'text/html','User-Agent':'Baglore-public-profile-reader/1.0'})
    try:
        with (opener or build_opener(NoRedirect)).open(request,timeout=30) as response:
            raw=response.read(3_000_001)
    except (OSError,TimeoutError):
        raise FetchError('Pump profile lookup failed') from None
    if len(raw)>3_000_000:raise FetchError('Pump profile page exceeds the lookup limit')
    return parse_pump_profile(raw.decode('utf-8'),identity,url,target)


def parse_pump_profile(html, identifier, url, target=None):
    chunks=[];decoder=json.JSONDecoder()
    for match in re.finditer(r'self\.__next_f\.push\(',html):
        try:
            value,_=decoder.raw_decode(html[match.end():])
        except ValueError:
            continue
        if isinstance(value,list) and len(value)>1 and value[0]==1 and isinstance(value[1],str):
            chunks.append(value[1])
    stream=''.join(chunks);users={}
    for match in re.finditer(r'"serverUser"\s*:\s*',stream):
        try:user,_=decoder.raw_decode(stream[match.end():])
        except ValueError:continue
        if isinstance(user,dict) and UUID.fullmatch(str(user.get('userId',''))):users[user['userId']]=user
    if len(users)!=1:raise FetchError('Pump profile could not be resolved unambiguously')
    user=next(iter(users.values()))
    if solana_address(identifier):
        matched=identifier in {user.get('address'),user.get('canonical_svm_wallet')}
    else:
        matched=str(user.get('username','')).casefold()==identifier.casefold()
    if not matched or user.get('is_banned'):
        raise FetchError('Pump returned a different or unavailable public profile')
    record={'identifier':identifier.casefold(),'userId':user['userId'],'username':user.get('username'),
            'sourceUrl':url,'observedAt':datetime.now(timezone.utc).isoformat(),'cacheHit':False}
    if target:atomic_json(target,record)
    return record
