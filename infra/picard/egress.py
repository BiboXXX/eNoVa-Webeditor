"""HTTPS CONNECT proxy: public IPs, fixed domains, no generic network forwarding."""
import asyncio
import ipaddress
import os
import socket

DEFAULT_DOMAINS = 'github.com,.githubusercontent.com,pypi.org,files.pythonhosted.org'


def allowed(host, domains):
    host = host.lower().rstrip('.')
    return any(host == rule or (rule.startswith('.') and host.endswith(rule))
               for rule in domains)


async def public_address(host):
    records = await asyncio.get_running_loop().getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    addresses = {record[4][0] for record in records}
    if not addresses or any(not ipaddress.ip_address(ip).is_global for ip in addresses):
        raise ValueError('non-public destination')
    # Connect to the checked literal IP, never resolve the name a second time.
    return sorted(addresses)[0]


async def relay(source, target):
    while True:
        data = await source.read(65536)
        if not data:
            return
        target.write(data)
        await target.drain()


async def handle(reader, writer, domains):
    upstream = None
    try:
        headers = await asyncio.wait_for(reader.readuntil(b'\r\n\r\n'), 10)
        method, authority, protocol = headers.split(b'\r\n', 1)[0].decode('ascii').split(' ')
        host, port = authority.rsplit(':', 1)
        if method != 'CONNECT' or protocol != 'HTTP/1.1' or port != '443' or not allowed(host, domains):
            raise ValueError('destination denied')
        address = await asyncio.wait_for(public_address(host), 10)
        remote_reader, upstream = await asyncio.wait_for(asyncio.open_connection(address, 443), 10)
        writer.write(b'HTTP/1.1 200 Connection Established\r\n\r\n')
        await writer.drain()
        tasks = [asyncio.create_task(relay(reader, upstream)),
                 asyncio.create_task(relay(remote_reader, writer))]
        try:
            await asyncio.wait(tasks, timeout=600, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
    except (ValueError, OSError, UnicodeError, asyncio.TimeoutError, asyncio.IncompleteReadError,
            asyncio.LimitOverrunError):
        writer.write(b'HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
    finally:
        if upstream:
            upstream.close()
            await upstream.wait_closed()
        writer.close()
        await writer.wait_closed()


async def main():
    domains = os.environ.get('ALLOWED_DOMAINS', DEFAULT_DOMAINS).lower().split(',')
    semaphore = asyncio.Semaphore(32)

    async def limited(reader, writer):
        async with semaphore:
            await handle(reader, writer, domains)

    server = await asyncio.start_server(limited, '0.0.0.0', 3128, limit=8192)
    async with server:
        await server.serve_forever()


if __name__ == '__main__':
    asyncio.run(main())
