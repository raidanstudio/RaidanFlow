import unittest
from unittest.mock import patch
from scripts import setup_cloudflare as cf


class Setup(unittest.TestCase):
    def run_setup(self, collision=False, policy_ok=True):
        self.saved = {}
        self.requests = []
        apps = {}
        def call(client, method, path, body=None, params=None):
            self.requests.append((method, path, body))
            if path.endswith('/dns_records') and method == 'GET':
                return [{'type':'A'}] if collision else []
            if path.endswith('/apps'):
                key = body['type']
                apps[path+'/'+key] = body if policy_ok else {}
                return {'id':key}
            if method == 'GET':
                if '/apps/' in path:
                    return apps[path]
                return {'status':'ready','tools':[{'name':'gflow_auth_status'}]}
            return {'id':'test'}
        with patch.object(cf,'api',call):
            return cf.provision(None,{'account':{'id':'account'},'name':'example.com','id':'zone'},
                                'owner@example.com','mesh','dummy',self.saved.__setitem__)

    def test_private_origin_and_owner(self):
        self.assertEqual(self.run_setup(),'https://mcp.example.com/mcp')
        self.assertEqual(self.requests[-1][2]['type'],'CNAME')
        self.assertEqual(self.requests[-1][2]['name'],'mcp.example.com')
        self.assertNotIn('dummy',str(self.saved))
        apps = [b for m,p,b in self.requests if p.endswith('/apps')]
        self.assertEqual([a['type'] for a in apps],['mcp','mcp_portal'])
        self.assertEqual(apps[0]['policies'],apps[1]['policies'])
        self.assertTrue(next(b for m,p,b in self.requests if p.endswith('/servers'))['secure_web_gateway'])

    def test_dns_collision_prevents_writes(self):
        with self.assertRaises(RuntimeError):
            self.run_setup(collision=True)
        self.assertFalse(self.saved)

    def test_missing_policy_stops_publication(self):
        with self.assertRaises(RuntimeError):
            self.run_setup(policy_ok=False)
        self.assertNotIn('dns',self.saved)
        self.assertNotIn('portal',self.saved)

    def test_bad_inputs(self):
        for args in [('example.com','owner@example.com','0.0.0.0'),
                     ('https://example.com','owner@example.com','100.70.1.1'),
                     ('example.com','*','100.70.1.1')]:
            with self.assertRaises(ValueError):
                cf.validate(*args)
