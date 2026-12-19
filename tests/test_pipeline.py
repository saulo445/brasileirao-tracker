import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from simulacao import simular
from coletar import (
    validar_dados,
    metadados_clubes,
    motivo_para_pular,
    main,
)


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

    def test_pula_temporada_encerrada_ja_salva(self):
        jogos = pd.DataFrame({"status": ["FINISHED"] * 380})
        salvos = pd.DataFrame({"status": ["FINISHED"] * 380})
        self.assertIsNotNone(motivo_para_pular(jogos, salvos))

    def test_nao_pula_quando_api_tudo_finalizado_mas_nada_salvo(self):
        jogos = pd.DataFrame({"status": ["FINISHED"] * 380})
        self.assertIsNone(motivo_para_pular(jogos, None))

    def test_nao_pula_quando_salvo_tem_pendente(self):
        jogos = pd.DataFrame({"status": ["FINISHED"] * 380})
        salvos = pd.DataFrame({"status": ["FINISHED"] * 379 + ["SCHEDULED"]})
        self.assertIsNone(motivo_para_pular(jogos, salvos))

    def test_pula_temporada_nova_sem_jogos_finalizados(self):
        jogos = pd.DataFrame({"status": ["SCHEDULED"] * 380})
        self.assertEqual(motivo_para_pular(jogos, None), "Temporada nova ainda sem base")

    def test_pula_temporada_nova_com_9_jogos_finalizados(self):
        jogos = pd.DataFrame({"status": ["FINISHED"] * 9 + ["SCHEDULED"] * 371})
        self.assertEqual(motivo_para_pular(jogos, None), "Temporada nova ainda sem base")

    def test_nao_pula_temporada_em_andamento(self):
        jogos = pd.DataFrame({"status": ["FINISHED"] * 15 + ["SCHEDULED"] * 365})
        self.assertIsNone(motivo_para_pular(jogos, None))

    def test_main_nao_grava_nem_chama_standings_ao_pular(self):
        jogos = pd.DataFrame({"status": ["FINISHED"] * 380})
        with patch.object(pd.DataFrame, "to_csv") as to_csv, \
             patch("coletar.jogos_temporada", return_value=jogos), \
             patch("coletar.jogos_salvos", return_value=pd.DataFrame({"status": ["FINISHED"] * 380})), \
             patch("coletar.buscar") as buscar, \
             patch("coletar.simular") as simular, \
             patch("coletar.validar_dados") as validar, \
             patch("coletar.salvar_metadados_clubes") as salvar:
            main()
            buscar.assert_not_called()
            simular.assert_not_called()
            validar.assert_not_called()
            salvar.assert_not_called()
            to_csv.assert_not_called()


if __name__ == "__main__":
    unittest.main()
