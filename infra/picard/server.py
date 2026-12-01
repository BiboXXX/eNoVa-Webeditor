"""Private MCP endpoint; reachable only by the dedicated tunnel network."""
import os
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import JSONResponse
import uvicorn

from jobs import Jobs

jobs = Jobs(os.environ.get('WORKSPACE', '/workspace'), os.environ.get('JOB_STATE', '/jobs'))
mcp = MCPServer('eNoVa-Webeditor development', version='0.1.0', instructions=(
    'Operate only on eNoVa-Webeditor. Read AGENTS.md before changing code. '
    'Commands execute in an isolated development container, not on Picard. '
    'There is no production Docker access. Use job_get to verify completion. '
    'Do not print credentials, private configurations or audio contents.'))


@mcp.tool()
def project_info() -> dict:
    """Return the workspace identity and actual capabilities; performs no device action."""
    return {'project': 'BiboXXX/eNoVa-Webeditor', 'workspace': str(jobs.workspace),
            'commands': True, 'production_deployment': False,
            'host_docker_socket': Path('/var/run/docker.sock').exists()}


@mcp.tool()
def job_start(argv: list[str], cwd: str = '.', timeout: int = 300) -> dict:
    """Start a command in the project container. Returns immediately with a job ID.

    Use argv arrays; for shell syntax explicitly use ['bash', '-lc', command].
    Timeout is 1..3600 seconds. Results may contain private data: request only
    relevant output. This can change project files and reach allowed internet sites.
    """
    return jobs.start(argv, cwd, timeout)


@mcp.tool()
def job_get(job_id: str, offset: int = 0, limit: int = 16384) -> dict:
    """Read job status and a bounded byte window of output, including exit code when done."""
    return jobs.get(job_id, offset, limit)


@mcp.tool()
def job_cancel(job_id: str) -> dict:
    """Kill a running job's process group; does not undo changes or external actions."""
    return jobs.cancel(job_id)


@mcp.custom_route('/healthz', methods=['GET'])
async def health(request):
    return JSONResponse({'ready': True, 'project': 'enova-webeditor', 'version': '0.1.0'})


def build_app():
    return mcp.streamable_http_app(
        stateless_http=True, json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=['workspace:8012', 'localhost:8012', '127.0.0.1:8012'],
            allowed_origins=[]))


if __name__ == '__main__':
    uvicorn.run(build_app(), host='0.0.0.0', port=8012, access_log=False)
