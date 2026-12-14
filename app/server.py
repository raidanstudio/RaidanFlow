"""Private Google Flow MCP service using the pinned upstream transport."""
from contextlib import asynccontextmanager
from functools import wraps
import hmac
import json
import logging
import os
from app import agent_skills
from pathlib import Path

from gflow_cli.config import get_settings
from gflow_cli.mcp import server as upstream
from gflow_cli.observability import configure_logging
from starlette.responses import JSONResponse
from starlette.routing import Route
from mcp_types import ToolAnnotations
from mcp.server.mcpserver.exceptions import ToolError

READ_ONLY_TOOLS = frozenset({
    'gflow_auth_status', 'gflow_get_credits', 'gflow_list_models',
    'gflow_list_projects', 'gflow_usage_stats', 'gflow_list_tools',
})
FLOW_TOOLS = frozenset({
    *READ_ONLY_TOOLS, 'gflow_agent_skills', 'gflow_generate_image', 'gflow_generate_video',
    'gflow_character_list', 'gflow_character_show', 'gflow_download_media',
    'gflow_upscale_image', 'gflow_upscale_video', 'gflow_instructions_list',
    'gflow_instructions_add', 'gflow_instructions_set_enabled', 'gflow_instructions_rm',
    'gflow_instructions_toggle_mode', 'gflow_instructions_apply', 'gflow_video_assemble',
    'gflow_character_create', 'gflow_character_voices', 'gflow_doctor_composer',
    'gflow_feedback', 'gflow_decompose_image_layers', 'gflow_generate_svg_layers',
    'gflow_check_media', 'gflow_media_trash', 'gflow_media_restore', 'gflow_movie_run',
    'gflow_video_captions', 'gflow_extend_video', 'gflow_edit_video',
})
# Compatibility for older commissioning scripts; use expected_tools for live mode.
ALLOWED_TOOLS = READ_ONLY_TOOLS
READ_OPERATIONS = READ_ONLY_TOOLS | frozenset({
    'gflow_agent_skills', 'gflow_character_list', 'gflow_character_show', 'gflow_character_voices',
    'gflow_instructions_list', 'gflow_check_media', 'gflow_doctor_composer',
})
GENERATION_TOOLS = frozenset({
    'gflow_generate_image', 'gflow_generate_video', 'gflow_upscale_image',
    'gflow_upscale_video', 'gflow_character_create', 'gflow_decompose_image_layers',
    'gflow_generate_svg_layers', 'gflow_movie_run', 'gflow_extend_video', 'gflow_edit_video',
})
POLICY_PATH = Path(__file__).resolve().parents[1] / 'config/generation-policy.json'


def expected_tools(no_spend):
    return READ_ONLY_TOOLS if no_spend else FLOW_TOOLS


def require_generation_approval(no_spend):
    if no_spend:
        return
    try:
        policy = json.loads(POLICY_PATH.read_text())
    except (OSError, ValueError) as exc:
        raise RuntimeError('Owner generation policy is missing or invalid') from exc
    if policy.get('owner_approved') is not True or policy.get('credit_limit') != 'unlimited':
        raise RuntimeError('This deployment requires the explicit unlimited-credit owner approval')


def captions_with_authored_srt(fn):
    @wraps(fn)
    async def checked(*args, **kwargs):
        if not kwargs.get('srt'):
            raise ToolError('Supply an authored srt file; external transcription services are outside this Google Flow deployment.')
        return await fn(*args, **kwargs)
    return checked


def movie_with_default_cap(fn):
    @wraps(fn)
    async def checked(**kwargs):
        if kwargs.get('max_credits') is None:
            kwargs['max_credits'] = agent_skills.MOVIE_CAP if get_settings().max_credits is None else get_settings().max_credits
        return await fn(**kwargs)
    return checked


class BearerOnly:
    """Authenticate before routing; never log credentials or request bodies."""
    def __init__(self, app, token):
        self.app = app
        self.token = token.encode()

    async def __call__(self, scope, receive, send):
        if scope['type'] == 'http':
            headers = dict(scope['headers'])
            scheme, _, value = headers.get(b'authorization', b'').partition(b' ')
            if scheme.lower() != b'bearer' or not hmac.compare_digest(value, self.token):
                await JSONResponse(
                    {'error': {'code': 'unauthorized', 'message': 'A valid Bearer token is required.'}},
                    status_code=401, headers={'WWW-Authenticate': 'Bearer realm="RaidanFlow"'},
                )(scope, receive, send)
                return
        await self.app(scope, receive, send)


def create_app():
    settings = get_settings()
    configure_logging(log_format=settings.log_format, log_level=settings.log_level)
    # MCP transport INFO logs include session identifiers; keep only its warnings/errors.
    logging.getLogger('mcp').setLevel(logging.WARNING)
    token = settings.daemon_token.get_secret_value() if settings.daemon_token else ''
    if len(token) < 32:
        raise RuntimeError('A daemon token of at least 32 characters is required')
    no_spend = upstream.no_spend_active()
    require_generation_approval(no_spend)
    allowed = expected_tools(no_spend)
    upstream._apply_mcp_lease_wait_default()
    upstream._register_surfaces()
    if not no_spend and 'gflow_agent_skills' not in upstream.server._tool_manager._tools:
        agent_skills.register(upstream.server)
    app = upstream.build_app(transport='http', host=os.environ.get('RAIDANFLOW_HOST', '0.0.0.0'), token=None)
    # This service publishes MCP only; upstream's image REST endpoints are outside its scope.
    app.router.routes[:] = [r for r in app.router.routes if not getattr(r, 'path', '').startswith('/v1/')]

    async def health(request):
        return JSONResponse({'status': 'ok', 'service': 'raidanflow', 'upstream_version': '0.117.0', 'no_spend': no_spend, 'credit_limit': None if not no_spend else 0, 'spending': 'disabled' if no_spend else 'owner-approved-unlimited', 'tools': sorted(allowed)})

    app.router.routes.append(Route('/healthz', health))
    inner = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(application):
        tools = await upstream.server.list_tools()
        names = {t.name for t in tools}
        if not allowed.issubset(names):
            raise RuntimeError('Pinned upstream tool registry does not match the approved allowlist')
        for name in names - allowed:
            upstream.server.remove_tool(name)
        for name in allowed:
            tool = upstream.server._tool_manager._tools[name]
            read_only = name in READ_OPERATIONS
            tool.annotations = ToolAnnotations(
                readOnlyHint=read_only,
                destructiveHint=name in GENERATION_TOOLS or name.endswith(('_trash', '_rm')),
                idempotentHint=read_only,
                openWorldHint=True,
            )
            if name == 'gflow_movie_run' and not getattr(tool.fn, '__raidanflow_movie__', False):
                tool.fn = movie_with_default_cap(tool.fn)
                tool.fn.__raidanflow_movie__ = True
                tool.parameters['properties']['max_credits']['description'] = (
                    f'Whole-run limit. This service supplies {agent_skills.MOVIE_CAP} if no other cap is configured.'
                )
                tool.description += ' RaidanFlow supplies a default numeric cap automatically.'
            if name == 'gflow_video_captions' and not getattr(tool.fn, '__raidanflow_srt_guard__', False):
                tool.fn = captions_with_authored_srt(tool.fn)
                tool.fn.__raidanflow_srt_guard__ = True
                tool.description += ' This deployment requires an authored srt; automatic external transcription is disabled.'
                tool.parameters.setdefault('required', []).append('srt')
        if not no_spend:
            upstream.server._lowlevel_server.instructions = (
                "Read gflow_agent_skills before using Flow. Also available via raidanflow://skills and raidanflow_workflow. "
                '\nRaidanFlow owner has enabled native Google Flow operations with an unlimited credit budget. '
                'Before each generation or paid edit, read available Flow credits, show the intended prompt, model, '
                'count, duration/resolution and any available quote, state that the credit limit is unlimited, '
                'and obtain explicit owner confirmation unless the owner already requested that exact operation. '
                'Activation itself is not a request to generate test content. Never automatically repeat a '
                'generation whose acceptance or charge is ambiguous. Reconcile its job/media state first. '
                'Use this account\'s Google Flow only. External voice, audio generation and transcription services '
                'are not part of this deployment. Some upstream UI operations may require a graphical display; '
                'report that limitation rather than claiming an unobserved successful generation.'
            )
        logging.getLogger('raidanflow').info('Starting MCP service; no_spend=%s tools=%s', no_spend, ','.join(sorted(allowed)))
        async with inner(application) as state:
            yield state

    app.router.lifespan_context = lifespan
    return BearerOnly(app, token)
