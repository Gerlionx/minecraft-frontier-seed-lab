import os
import runpy
import unittest
from pathlib import Path


UI_PATH = Path(__file__).resolve().parents[1] / "frontier" / "scripts" / "seed-lab-ui.py"


class SeedLabConfigTests(unittest.TestCase):
    def load_ui(self, **overrides):
        names = (
            "SEED_LAB_CONFIG",
            "SEED_LAB_DATA_DIR",
            "SEED_LAB_SERVER_DIR",
            "SEED_LAB_STATE_DIR",
            "SEED_LAB_REGISTRY",
            "SEED_LAB_CANDIDATES_DIR",
            "SEED_LAB_LOG_FILE",
            "SEED_LAB_MINECRAFT_PORT",
            "SEED_LAB_BLUEMAP_PORT",
            "SEED_LAB_MAX_RADIUS_BLOCKS",
        )
        previous = {name: os.environ.get(name) for name in names}
        try:
            for name in names:
                os.environ.pop(name, None)
            os.environ["SEED_LAB_CONFIG"] = str(UI_PATH.with_name("missing-test-config.env"))
            os.environ.update(overrides)
            return runpy.run_path(str(UI_PATH))
        finally:
            for name in names:
                os.environ.pop(name, None)
                if previous[name] is not None:
                    os.environ[name] = previous[name]

    def test_local_defaults_remain_unchanged(self):
        settings = self.load_ui()
        self.assertEqual(settings["MINECRAFT_PORT"], 25565)
        self.assertEqual(settings["BLUEMAP_PORT"], 8100)
        self.assertEqual(settings["MAX_RADIUS_BLOCKS"], 2048)
        self.assertEqual(settings["SIZES"], (1024, 2048, 3072, 4096))

    def test_custom_ports_paths_and_generation_limit(self):
        settings = self.load_ui(
            SEED_LAB_DATA_DIR="/srv/frontier-data",
            SEED_LAB_SERVER_DIR="/srv/frontier-data/paper",
            SEED_LAB_MINECRAFT_PORT="25575",
            SEED_LAB_BLUEMAP_PORT="8101",
            SEED_LAB_MAX_RADIUS_BLOCKS="7500",
        )
        self.assertEqual(settings["SERVER"], Path("/srv/frontier-data/paper"))
        self.assertEqual(settings["MINECRAFT_PORT"], 25575)
        self.assertEqual(settings["BLUEMAP_PORT"], 8101)
        self.assertEqual(settings["SIZES"][-1], 15000)


if __name__ == "__main__":
    unittest.main()