"""Real calls to the configured LLM provider; skipped without GEMINI_API_KEY."""

import os
import unittest

from llm_fixtures import sample_result
from llm_service import LLMService, build_provider, settings_from_env

SETTINGS = settings_from_env()


@unittest.skipUnless(
    SETTINGS.configured and os.getenv("LLM_INTEGRATION", "1") != "0",
    "GEMINI_API_KEY não configurada (ou LLM_INTEGRATION=0).",
)
class GeminiIntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service = LLMService(
            build_provider(SETTINGS), max_context_chars=SETTINGS.max_context_chars
        )

    def test_driver_instructions_cite_only_real_ids(self):
        answer = self.service.driver_instructions(sample_result(), vehicle_id="VEIC-01")

        self.assertIn("VEIC-01", answer.content)
        self.assertIn("ENT-01", answer.content)
        self.assertEqual(answer.validation.ids_desconhecidos, [])

    def test_question_is_grounded_in_the_data(self):
        answer = self.service.ask(
            sample_result(), "Qual veículo leva a insulina e em que ordem ela é entregue?"
        )

        self.assertIn("VEIC-01", answer.content)
        self.assertEqual(answer.validation.ids_desconhecidos, [])


if __name__ == "__main__":
    unittest.main()
