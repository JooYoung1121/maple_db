import unittest
from unittest.mock import patch

from api.routes import icon_proxy


class NeoTokyoIconTest(unittest.TestCase):
    @patch.object(icon_proxy, "_source_url", side_effect=AssertionError("external lookup"))
    def test_local_art_available_without_network(self, _lookup):
        for mob_id in [*range(9400253, 9400261), 9400263, 9400266, 9400270, 9400271]:
            with self.subTest(mob_id=mob_id):
                response = icon_proxy.get_icon("mob", str(mob_id))
                self.assertEqual(response.media_type, "image/png")
                self.assertEqual(response.body, (icon_proxy.NEO_TOKYO_ART / f"mob_{mob_id}.png").read_bytes())
                self.assertIn("immutable", response.headers["cache-control"])

    def test_other_ids_still_use_existing_source(self):
        for kind, entity_id in [("item", 9400263), ("mob", 8810018)]:
            with self.subTest(kind=kind), patch.object(icon_proxy, "_source_url", return_value="fallback") as lookup:
                with patch.object(icon_proxy, "CACHE_DIR", icon_proxy.BUNDLED_DIR):
                    self.assertIsNone(icon_proxy.load_icon(kind, entity_id, tries=0))
                lookup.assert_called_once_with(kind, entity_id)
