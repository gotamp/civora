import unittest

from local_ad_agent.creative import generate_creative


class CreativeTests(unittest.TestCase):
    def test_missing_fields_returns_error(self) -> None:
        result = generate_creative({"brand": "Acme"})
        self.assertFalse(result["ok"])
        self.assertIn("missing required fields", result["error"])

    def test_fallback_structure(self) -> None:
        result = generate_creative(
            {
                "brand": "Acme",
                "product": "Cold Brew",
                "audience": "commuters",
                "objective": "increase morning visits",
                "tone": "energetic",
                "placement": "entrance TV",
                "constraints": "short copy",
            }
        )
        self.assertTrue(result["ok"])
        self.assertIn(result["mode"], {"openai", "fallback"})
        self.assertIn("creative", result)
        self.assertIn("headline_options", result["creative"])


if __name__ == "__main__":
    unittest.main()
