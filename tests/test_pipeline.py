import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from simulacao import simular
from coletar import validar_dados, metadados_clubes


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        latest = max((self.root / "data/classificacao").glob("*.csv"))
        self.table = pd.read_csv(latest)
        self.games = pd.read_csv(self.root / "data/jogos.csv")

    def test_crest_permissions(self):
        data = {"standings": [{"type": "TOTAL", "table": [
            {"team": {"id": 1, "name": "A", "crest": "https://crests.football-data.org/1.png"}},
            {"team": {"id": 2, "name": "B", "crest": "https://crests.football-data.org/2.png"}},
            {"team": {"id": 3, "name": "C", "crest": "https://example.org/3.png"}},
            {"team": {"id": 4, "name": "D"}},
        ]}]}
        result = metadados_clubes(data, {"1": "permission", "3": "permission", "4": "permission"})
        self.assertEqual(result[0]["crest"], "https://crests.football-data.org/1.png")
        self.assertTrue(all(not item["crest"] for item in result[1:]))

    def test_simulation_is_reproducible(self):
        a = simular(self.table, self.games, n=10000)
        b = simular(self.table, self.games, n=10000)
        pd.testing.assert_frame_equal(a, b)
        validar_dados(self.table, self.games, a)

    def test_rejects_duplicate_team(self):
        probs = simular(self.table, self.games, n=10000)
        bad = self.table.copy()
        bad.loc[1, "time"] = bad.loc[0, "time"]
        with self.assertRaises(ValueError):
            validar_dados(bad, self.games, probs)

    def test_rejects_invalid_probability(self):
        probs = simular(self.table, self.games, n=10000)
        probs.loc[0, "prob_campeao"] = 101
        with self.assertRaises(ValueError):
            validar_dados(self.table, self.games, probs)


if __name__ == "__main__":
    unittest.main()
