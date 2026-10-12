import unittest
from unittest.mock import patch

from openai import DefaultHttpxClient

from llm_client import InternChatClient


class DirectTransportTests(unittest.TestCase):
    def test_initial_and_replacement_clients_bypass_system_proxies(self):
        with patch("llm_client.InternSDKClient") as sdk:
            client = InternChatClient(
                api_key="test-key",
                base_url="https://example.invalid/v1",
                timeout=12,
                max_retries=0,
            )
            failed_client = client.client
            client._replace_failed_sdk_client(failed_client)
            self.assertEqual(sdk.call_count, 2)
            for call in sdk.call_args_list:
                transport = call.kwargs["http_client"]
                try:
                    self.assertIsInstance(transport, DefaultHttpxClient)
                    self.assertFalse(transport.trust_env)
                    self.assertTrue(transport._transport._pool._ssl_context.check_hostname)
                    self.assertEqual(call.kwargs["timeout"], 12)
                    self.assertEqual(call.kwargs["max_retries"], 0)
                finally:
                    transport.close()


if __name__ == "__main__":
    unittest.main()
