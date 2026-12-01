import asyncio
from pathlib import Path
import socket
import sys
import unittest
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import egress


class EgressTests(unittest.IsolatedAsyncioTestCase):
    def test_exact_and_suffix_domains(self):
        domains = egress.DEFAULT_DOMAINS.split(',')
        self.assertTrue(egress.allowed('github.com', domains))
        self.assertTrue(egress.allowed('raw.githubusercontent.com', domains))
        for name in ['github.com.evil.example', 'evilgithub.com', 'localhost',
                     '192.168.26.39', 'api.openai.com', 'metadata.google.internal']:
            self.assertFalse(egress.allowed(name, domains))

    async def test_private_and_mixed_dns_are_rejected(self):
        loop = asyncio.get_running_loop()
        for ips in [['127.0.0.1'], ['169.254.169.254'], ['::1'],
                    ['::ffff:127.0.0.1'], ['140.82.112.3', '10.0.0.1']]:
            records = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (ip, 443)) for ip in ips]
            with patch.object(loop, 'getaddrinfo', AsyncMock(return_value=records)):
                with self.assertRaises(ValueError):
                    await egress.public_address('github.com')

    async def test_public_dns_returns_checked_literal(self):
        records = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('140.82.112.3', 443))]
        with patch.object(asyncio.get_running_loop(), 'getaddrinfo', AsyncMock(return_value=records)):
            self.assertEqual(await egress.public_address('github.com'), '140.82.112.3')

    async def test_connect_denial_and_malformed_requests(self):
        class Writer:
            def __init__(self):
                self.data = b''
            def write(self, data):
                self.data += data
            async def drain(self):
                pass
            def close(self):
                pass
            async def wait_closed(self):
                pass
        for request in [b'GET http://github.com/ HTTP/1.1\r\n\r\n',
                        b'CONNECT github.com:22 HTTP/1.1\r\n\r\n',
                        b'CONNECT localhost:443 HTTP/1.1\r\n\r\n',
                        b'invalid\r\n\r\n']:
            reader, writer = asyncio.StreamReader(), Writer()
            reader.feed_data(request)
            reader.feed_eof()
            await egress.handle(reader, writer, egress.DEFAULT_DOMAINS.split(','))
            self.assertIn(b'403 Forbidden', writer.data)


if __name__ == '__main__':
    unittest.main()
