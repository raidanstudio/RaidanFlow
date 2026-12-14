"""Exercise the deployed adapter without generating or changing Flow content."""
import argparse
import json
from pathlib import Path
import sys

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.server import expected_tools


def decode(response):
    response.raise_for_status()
    if 'text/event-stream' in response.headers.get('content-type', ''):
        return json.loads(next(s[6:] for s in response.text.splitlines() if s.startswith('data: ')))
    return response.json()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', default=None)
    parser.add_argument('--expected-mode', choices=['read-only', 'full'])
    args = parser.parse_args()
    load_dotenv(ROOT / '.env')
    from gflow_cli.config import get_settings
    token = get_settings().daemon_token.get_secret_value()
    import os
    from urllib.parse import urlparse
    from ipaddress import ip_address
    host = os.getenv('RAIDANFLOW_HOST', '127.0.0.1')
    base = (args.url or f'http://{host}:18763').rstrip('/')
    target = urlparse(base)
    if target.scheme != 'http' or not (ip_address(target.hostname).is_loopback or target.hostname == host):
        parser.error('Only the local service or loopback may receive the daemon credential')
    (ROOT / 'config').mkdir(mode=0o700, exist_ok=True)
    headers = {'Authorization': 'Bearer ' + token, 'Accept': 'application/json, text/event-stream'}
    with httpx.Client(timeout=90, trust_env=False) as client:
        for path in ['/healthz', '/mcp']:
            assert client.get(base + path).status_code == 401
            assert client.get(base + path, headers={'Authorization': 'Bearer invalid'}).status_code == 401
        health = client.get(base + '/healthz', headers=headers)
        health.raise_for_status()
        no_spend = health.json()['no_spend']
        if args.expected_mode:
            assert no_spend == (args.expected_mode == 'read-only'), 'Unexpected service spending mode'
        allowed = expected_tools(no_spend)
        response = client.post(base + '/mcp', headers=headers, json={'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-11-25', 'capabilities': {}, 'clientInfo': {'name': 'raidanflow-commissioning', 'version': '1'}}})
        init = decode(response)['result']
        headers['MCP-Protocol-Version'] = init['protocolVersion']
        if session := response.headers.get('mcp-session-id'):
            headers['Mcp-Session-Id'] = session
        client.post(base + '/mcp', headers=headers, json={'jsonrpc': '2.0', 'method': 'notifications/initialized'}).raise_for_status()
        tools = decode(client.post(base + '/mcp', headers=headers, json={'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'}))['result']['tools']
        assert {t['name'] for t in tools} == allowed
        assert all(t['inputSchema']['type'] == 'object' for t in tools)
        (ROOT / 'config/service-tools.json').write_text(json.dumps(tools, ensure_ascii=False, indent=2) + '\n')
        print(json.dumps({'health': True, 'no_spend': no_spend, 'unauthorized': 401, 'invalid_token': 401, 'initialize': True, 'protocol': init['protocolVersion'], 'session': bool(session), 'tools_count': len(tools), 'tools': sorted(allowed), 'schemas': True}), flush=True)
        if not no_spend:
            assert 'gflow_agent_skills' in init['instructions']
            def read(ident, method, params):
                result = decode(client.post(base + '/mcp', headers=headers, json={
                    'jsonrpc': '2.0', 'id': ident, 'method': method, 'params': params
                }))['result']
                assert not result.get('isError')
                return json.dumps(result)
            assert 'initial_frame' in read(6, 'tools/call', {'name': 'gflow_agent_skills', 'arguments': {'topic': 'video'}})
            assert 'gflow_movie_run' in read(7, 'resources/read', {'uri': 'raidanflow://skills'})
            assert 'gflow_generate_image' in read(8, 'prompts/get', {'name': 'raidanflow_workflow', 'arguments': {'topic': 'image'}})
            print('Agent tool, resource and prompt verified', flush=True)
        for ident, name in [(3, 'gflow_auth_status'), (4, 'gflow_get_credits')]:
            result = decode(client.post(base + '/mcp', headers=headers, json={'jsonrpc': '2.0', 'id': ident, 'method': 'tools/call', 'params': {'name': name, 'arguments': {'profile': 'default'}}}))['result']
            assert not result.get('isError'), name
            data = result.get('structuredContent')
            if not data:
                data = json.loads(next(c['text'] for c in result['content'] if c['type'] == 'text'))
            assert data.get('status') in ('authenticated', 'ok'), name
            safe = {k: data[k] for k in ('status', 'authenticated', 'credits', 'subscription_credits') if k in data}
            print(json.dumps({'tool': name, **safe}), flush=True)
        bad = decode(client.post(base + '/mcp', headers=headers, json={'jsonrpc': '2.0', 'id': 5, 'method': 'raidanflow/nonexistent'}))
        assert bad.get('error', {}).get('code') == -32601
        print(json.dumps({'structured_unknown_method_error': True}), flush=True)


if __name__ == '__main__':
    main()
