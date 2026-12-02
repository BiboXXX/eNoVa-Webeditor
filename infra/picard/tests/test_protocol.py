"""Exercise the SDK's real ASGI transport, not a mock JSON dispatcher."""
import importlib
from functools import wraps
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import httpx
    import mcp.server.mcpserver
    HAS_SDK = True
except ImportError:
    HAS_SDK = False
    if os.environ.get('REQUIRE_MCP') == '1':
        raise


def with_lifespan(test):
    @wraps(test)
    async def run(self):
        # AnyIO requires entering and leaving the lifespan in the SAME task.
        # unittest runs asyncSetUp and asyncTearDown in different tasks.
        async with self.app.router.lifespan_context(self.app):
            await test(self)
    return run


@unittest.skipUnless(HAS_SDK, 'MCP SDK dependencies unavailable in this local interpreter')
class ProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        os.environ.pop('ENOVA_OPS_SOCKET', None)
        os.environ['WORKSPACE'] = self.temp.name
        os.environ['JOB_STATE'] = str(Path(self.temp.name) / 'jobs')
        sys.modules.pop('server', None)
        self.server = importlib.import_module('server')
        self.app = self.server.build_app()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),
                                       base_url='http://workspace:8012')

    async def asyncTearDown(self):
        await self.client.aclose()
        self.temp.cleanup()

    async def call(self, method, params, headers=None):
        return await self.client.post('/mcp', json={
            'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params},
            headers={'Accept': 'application/json, text/event-stream', **(headers or {})})

    @with_lifespan
    async def test_initialization_and_tools(self):
        response = await self.call('initialize', {
            'protocolVersion': '2025-03-26', 'capabilities': {},
            'clientInfo': {'name': 'test', 'version': '1'}})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn('result', response.json())
        listed = await self.call('tools/list', {})
        names = {tool['name'] for tool in listed.json()['result']['tools']}
        self.assertEqual(names, {'project_info', 'job_start', 'job_get', 'job_cancel'})
        info = await self.call('tools/call', {'name': 'project_info', 'arguments': {}})
        self.assertFalse(info.json()['result'].get('isError', False), info.text)
        self.assertIn('production_deployment', info.text)

    @with_lifespan
    async def test_operations_are_explicit_and_unavailable_without_socket(self):
        # Enable only for this reloaded server instance; no fake successful host action.
        os.environ['ENOVA_OPS_SOCKET'] = str(Path(self.temp.name) / 'absent.sock')
        try:
            self.server = importlib.reload(self.server)
            ops_app = self.server.build_app()
            async with ops_app.router.lifespan_context(ops_app):
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=ops_app), base_url='http://workspace:8012') as client:
                    response = await client.post('/mcp', json={'jsonrpc': '2.0', 'id': 1, 'method': 'tools/list', 'params': {}}, headers={'Accept': 'application/json, text/event-stream'})
                    names = {tool['name'] for tool in response.json()['result']['tools']}
                    self.assertTrue({'production_status', 'production_logs', 'production_config_check', 'production_update', 'production_rollback', 'production_job_get'} <= names)
            self.assertEqual(self.server.production_status()['error'], 'operations_unavailable')
        finally:
            os.environ.pop('ENOVA_OPS_SOCKET', None)

    @with_lifespan
    async def test_host_and_origin_protection(self):
        response = await self.call('tools/list', {}, {'Host': 'attacker.example'})
        self.assertGreaterEqual(response.status_code, 400)
        response = await self.call('tools/list', {}, {'Origin': 'https://attacker.example'})
        self.assertGreaterEqual(response.status_code, 400)

    @with_lifespan
    async def test_health(self):
        response = await self.client.get('/healthz')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['ready'])
