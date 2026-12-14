import unittest
from unittest.mock import AsyncMock, patch
from app import agent_skills, server


class SkillsTests(unittest.IsolatedAsyncioTestCase):
    def test_guide(self):
        self.assertIn('initial_frame', agent_skills.gflow_agent_skills('video'))
        self.assertNotIn('gflow_movie_run', agent_skills.gflow_agent_skills('image'))
        self.assertIn('gflow_agent_skills', server.READ_OPERATIONS)
        self.assertNotIn('gflow_agent_skills', server.expected_tools(True))

    async def test_movie_numeric_fallback(self):
        invoke = AsyncMock()
        movie = server.movie_with_default_cap(invoke)
        with patch.object(server, 'get_settings') as settings:
            settings.return_value.max_credits = None
            await movie(max_credits=None)
            invoke.assert_awaited_with(max_credits=9007199254740991)
            settings.return_value.max_credits = 15
            await movie()
            invoke.assert_awaited_with(max_credits=15)
            await movie(max_credits=0)
            invoke.assert_awaited_with(max_credits=0)
