import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from simulacao import simular
from coletar import validar_dados


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        latest = max((self.root / "data/classificacao").glob("*.csv"))
        self.table = pd.read_csv(latest)
        self.games = pd.read_csv(self.root / "data/jogos.csv")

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
