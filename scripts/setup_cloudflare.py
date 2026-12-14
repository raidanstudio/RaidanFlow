"""Bootstrap a dedicated MCP portal. Never import credentials from a different deployment."""
import getpass
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
import uuid

import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / 'config' / 'portal-setup.json'
CALLBACKS = ['https://chatgpt.com/connector_platform_oauth_redirect',
             'https://chatgpt.com/connector/oauth/*']


def api(client, method, path, body=None, params=None):
    response = client.request(method, path, json=body, params=params)
    if not response.is_success:
        raise RuntimeError(f'{method} {path} failed (HTTP {response.status_code}). Check permissions and existing resources.')
    payload = response.json()
    if not payload.get('success'):
        raise RuntimeError(f'Cloudflare refused {method} {path}')
    return payload['result']


def validate_identity(domain, email):
    if not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}', domain):
        raise ValueError('Enter a zone name without scheme or path.')
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
        raise ValueError('One exact owner email is required.')


def validate(domain, email, host):
    validate_identity(domain, email)
    if ipaddress.IPv4Address(host) not in ipaddress.ip_network('100.64.0.0/10'):
        raise ValueError('Install on a Mesh IPv4 address first.')


def provision(client, zone, email, mesh, bearer, save):
    base = '/accounts/' + zone['account']['id']
    dns = '/zones/' + zone['id'] + '/dns_records'
    access = base + '/access'
    mcp = access + '/ai-controls/mcp'
    origin, portal = 'gflow.' + zone['name'], 'mcp.' + zone['name']
    for name in (origin, portal):
        if api(client, 'GET', dns, params={'name':name}):
            raise RuntimeError('Existing DNS record for ' + name + '. No overwrite.')
    def create(label, path, **body):
        result = api(client, 'POST', path, body)
        save(label, result['id'])
        return result

    create('route', base + '/zerotrust/routes/hostname', hostname=origin, tunnel_id=mesh)
    policy = create('policy', access + '/policies', name='RaidanFlow owner', decision='allow',
                    include=[{'email':{'email':email}}])
    shared = dict(policies=[{'id':policy['id'], 'precedence':1}], session_duration='24h')
    def protect(label, **body):
        app = create(label, access + '/apps', **shared, **body)
        check = api(client, 'GET', access + '/apps/' + app['id'])
        if [p.get('id') for p in check.get('policies', [])] != [policy['id']]:
            raise RuntimeError('Owner policy verification failed. Portal publication stopped.')
        return check

    sid = 'raidan-flow'
    create('server', mcp + '/servers', id=sid, name='RaidanFlow Google Flow',
           hostname=f'http://{origin}:18763/mcp', auth_type='bearer',
           auth_credentials=bearer, secure_web_gateway=True)
    protect('server_app', type='mcp', name='RaidanFlow server',
            destinations=[{'type':'via_mcp_server_portal', 'mcp_server_id':sid}])
    api(client, 'POST', mcp + '/servers/' + sid + '/sync')
    for _ in range(12):
        service = api(client, 'GET', mcp + '/servers/' + sid)
        if service.get('status') == 'ready' and service.get('tools'):
            break
        time.sleep(5)
    else:
        raise RuntimeError('Check Mesh routing and Gateway. Server did not become ready.')
    create('portal', mcp + '/portals', id='raidanflow', name='RaidanFlow', hostname=portal,
           servers=[{'server_id':sid, 'default_disabled':False}])
    app = protect('portal_app', type='mcp_portal', name='RaidanFlow portal', domain=portal,
                  destinations=[{'type':'public','uri':portal}],
                  oauth_configuration={'enabled':True,
                      'grant':{'session_duration':'24h','access_token_lifetime':'15m'},
                      'dynamic_client_registration':{'enabled':True,'allowed_uris':CALLBACKS,
                          'allow_any_on_localhost':True,'allow_any_on_loopback':True}})
    dcr = app.get('oauth_configuration', {}).get('dynamic_client_registration', {})
    if not dcr.get('enabled') or not set(CALLBACKS).issubset(dcr.get('allowed_uris', [])):
        raise RuntimeError('Check managed OAuth settings before publishing DNS.')
    records = api(client,'GET',dns,params={'name':portal})
    if not records:
        create('dns', dns, type='CNAME', name=portal, content='gateway.agents.cloudflare.com', proxied=True)
    elif len(records) != 1 or records[0]['content'] != 'gateway.agents.cloudflare.com' or not records[0]['proxied']:
        raise RuntimeError('Unexpected portal record. Check DNS.')
    return 'https://' + portal + '/mcp'


def main():
    os.umask(0o077)
    if STATE.exists():
        sys.exit('Existing setup record. Review config/portal-setup.json before starting another deployment.')
    settings = dotenv_values(ROOT / '.env')
    host = settings.get('RAIDANFLOW_HOST', '')
    bearer = settings.get('GFLOW_DAEMON_TOKEN') or ''
    if len(bearer) < 32 or not sys.stdin.isatty():
        sys.exit('Run install.sh first and use an interactive terminal.')
    domain = input('Active Cloudflare zone (example.com): ').strip().lower()
    email = input('Owner email accepted by your Zero Trust identity provider: ').strip()
    validate(domain, email, host)
    mesh = str(uuid.UUID(input('Mesh connector UUID on this machine: ').strip()))
    origin = 'gflow.' + domain
    try:
        resolved = socket.gethostbyname_ex(origin)[2]
    except socket.gaierror as exc:
        if exc.errno != socket.EAI_NONAME:
            raise
        if input(f'Append {host} {origin} to /etc/hosts using sudo? [y/N] ') != 'y':
            sys.exit('Configure local name resolution and rerun this script.')
        subprocess.run(['sudo','tee','-a','/etc/hosts'], input=f'\n{host} {origin} # RaidanFlow\n',
                       text=True, check=True, stdout=subprocess.DEVNULL)
        resolved = socket.gethostbyname_ex(origin)[2]
    if resolved != [host]:
        sys.exit('Conflicting hostname. Check local DNS and /etc/hosts.')
    secret = getpass.getpass('Cloudflare API token (not saved): ').strip()
    with httpx.Client(base_url='https://api.cloudflare.com/client/v4/', timeout=90, trust_env=False,
                      headers={'Authorization':'Bearer '+secret}) as client:
        zones = api(client,'GET','/zones',params={'name':domain,'status':'active'})
        if len(zones) != 1 or zones[0]['name'] != domain:
            sys.exit('An active zone is required.')
        zone = zones[0]
        print('Account',zone['account']['name'],'| private origin',origin,'| portal mcp.'+domain,'| owner',email)
        if input('Create dedicated resources? Type CREATE: ') != 'CREATE':
            return
        state = {}
        def save(key, value):
            state[key] = value
            STATE.write_text(json.dumps(state,indent=2))
            STATE.chmod(0o600)
        print(provision(client, zone, email, mesh, bearer, save))


if __name__ == '__main__':
    try:
        main()
    except (httpx.HTTPError, OSError, ValueError, RuntimeError, KeyError) as error:
        sys.exit(str(error) if isinstance(error, RuntimeError) else
                 'Check input, local name resolution and API connectivity. See README for recovery.')
