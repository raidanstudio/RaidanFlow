import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from app import server
from mcp.server.mcpserver.exceptions import ToolError


class GenerationPolicyTests(unittest.TestCase):
    def test_read_only_boot_does_not_need_paid_approval(self):
        with patch.object(server, 'POLICY_PATH', Path('/missing/raidanflow-policy')):
            server.require_generation_approval(True)

    def test_paid_boot_fails_closed_without_explicit_owner_approval(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]) as directory:
            path = Path(directory) / 'policy.json'
            with patch.object(server, 'POLICY_PATH', path):
                with self.assertRaises(RuntimeError):
                    server.require_generation_approval(False)
                for policy in [{}, {'owner_approved': False, 'credit_limit': 'unlimited'}, {'owner_approved': True}]:
                    path.write_text(json.dumps(policy))
                    with self.assertRaises(RuntimeError):
                        server.require_generation_approval(False)
                path.write_text(json.dumps({'owner_approved': True, 'credit_limit': 'unlimited'}))
                server.require_generation_approval(False)

    def test_full_google_flow_surface_excludes_external_generation_services(self):
        self.assertTrue({'gflow_generate_image', 'gflow_generate_video', 'gflow_edit_video', 'gflow_extend_video', 'gflow_movie_run'}.issubset(server.expected_tools(False)))
        self.assertTrue({'gflow_voice_tts', 'gflow_narrate', 'gflow_generate_audio', 'gflow_video_transcribe'}.isdisjoint(server.expected_tools(False)))


class CaptionBoundaryTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_srt_never_calls_external_transcription_path(self):
        fn = AsyncMock()
        guarded = server.captions_with_authored_srt(fn)
        with self.assertRaises(ToolError):
            await guarded(file='unused.mp4', srt=None)
        fn.assert_not_awaited()
        await guarded(file='unused.mp4', srt='authored.srt')
        fn.assert_awaited_once_with(file='unused.mp4', srt='authored.srt')


if __name__ == '__main__':
    unittest.main()
