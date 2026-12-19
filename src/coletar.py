"""Coleta a classificação e os jogos do Brasileirão e salva em CSV.

Fonte: https://www.football-data.org (API v4, plano gratuito).
A chave da API vem da variável de ambiente FOOTBALL_API_KEY (GitHub Secrets).
"""
import os
import json
from urllib.parse import urlsplit
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests

from simulacao import simular

API = "https://api.football-data.org/v4/competitions/BSA"
PASTA = Path(__file__).resolve().parent.parent / "data"


def buscar(caminho: str) -> dict:
    chave = os.environ.get("FOOTBALL_API_KEY")
    if not chave:
        raise SystemExit("Defina a variável de ambiente FOOTBALL_API_KEY.")
    resp = requests.get(f"{API}/{caminho}", headers={"X-Auth-Token": chave}, timeout=30)
    resp.raise_for_status()
    return resp.json()


def classificacao_atual(dados=None) -> pd.DataFrame:
    if dados is None:
        dados = buscar("standings")
    tabela = next(s["table"] for s in dados["standings"] if s["type"] == "TOTAL")
    return pd.DataFrame([{
        "posicao": t["position"],
        "time": t["team"].get("shortName") or t["team"]["name"],
        "pontos": t["points"],
        "jogos": t["playedGames"],
        "vitorias": t["won"],
        "empates": t["draw"],
        "derrotas": t["lost"],
        "gols_pro": t["goalsFor"],
        "gols_contra": t["goalsAgainst"],
        "saldo": t["goalDifference"],
    } for t in tabela])


def metadados_clubes(dados, autorizados):
    """URLs de escudos somente para IDs com autorização documentada."""
    tabela = next(s["table"] for s in dados["standings"] if s["type"] == "TOTAL")
    clubes = []
    for linha in tabela:
        t = linha["team"]
        url = t.get("crest") or ""
        try:
            partes = urlsplit(url)
            segura = (partes.scheme == "https" and
                      partes.netloc == "crests.football-data.org" and
                      partes.path.lower().endswith((".png", ".svg", ".webp", ".jpg", ".jpeg")))
        except ValueError:
            segura = False
        clubes.append({
            "id": t.get("id"),
            "time": t.get("shortName") or t["name"],
            "sigla": t.get("tla") or "",
            "crest": url if str(t.get("id")) in autorizados and segura else "",
        })
    return clubes


def salvar_metadados_clubes(dados):
    config = PASTA.parent / "config" / "escudos_autorizados.json"
    autorizados = json.loads(config.read_text(encoding="utf-8"))
    clubes = metadados_clubes(dados, autorizados)
    (PASTA / "clubes.json").write_text(
        json.dumps(clubes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def jogos_temporada() -> pd.DataFrame:
    dados = buscar("matches")
    return pd.DataFrame([{
        "rodada": m["matchday"],
        "data_utc": m["utcDate"],
        "status": m["status"],
        "casa": m["homeTeam"].get("shortName") or m["homeTeam"]["name"],
        "fora": m["awayTeam"].get("shortName") or m["awayTeam"]["name"],
        "gols_casa": m["score"]["fullTime"]["home"],
        "gols_fora": m["score"]["fullTime"]["away"],
    } for m in dados["matches"]])


def jogos_salvos() -> pd.DataFrame | None:
    """Jogos já salvos em data/jogos.csv, ou None se o arquivo ainda não existe."""
    caminho = PASTA / "jogos.csv"
    if not caminho.exists():
        return None
    return pd.read_csv(caminho)


def motivo_para_pular(jogos: pd.DataFrame, salvos: pd.DataFrame | None) -> str | None:
    """Motivo para pular a coleta de hoje, ou None se ela deve acontecer.

    Temporada encerrada: todos os jogos da API estão FINISHED e o arquivo salvo
    também (só pula se algo já foi gravado). Temporada nova ainda sem base:
    menos de 10 jogos FINISHED quebraria a simulação (média de gols vazia ou zero).
    """
    finalizados = int((jogos["status"] == "FINISHED").sum())
    todos_acabados = len(jogos) > 0 and finalizados == len(jogos)

    if todos_acabados:
        if salvos is None:
            return None  # nada gravado ainda: a coleta final precisa acontecer
        if not int((salvos["status"] != "FINISHED").sum()):
            return "Temporada encerrada"

    if finalizados < 10:
        return "Temporada nova ainda sem base"

    return None


def validar_dados(tabela, jogos, probs):
    """Falha antes de publicar dados inconsistentes."""
    if len(tabela) != 20 or tabela["time"].nunique() != 20:
        raise ValueError("Classificação deve conter 20 equipes únicas.")
    if tabela.isna().any().any():
        raise ValueError("Classificação contém valores ausentes.")
    if set(jogos["casa"]) | set(jogos["fora"]) != set(tabela["time"]):
        raise ValueError("Equipes dos jogos não correspondem à classificação.")
    if len(jogos) != 380 or jogos.duplicated(["casa", "fora"]).any():
        raise ValueError("Calendário incompleto ou partidas duplicadas.")
    finalizados = jogos[jogos["status"] == "FINISHED"]
    if finalizados[["gols_casa", "gols_fora"]].isna().any().any():
        raise ValueError("Partida finalizada sem placar.")
    if not (tabela["jogos"] == tabela["vitorias"] + tabela["empates"] + tabela["derrotas"]).all():
        raise ValueError("Total de jogos inconsistente.")
    if len(probs) != 20 or set(probs["time"]) != set(tabela["time"]) or probs.isna().any().any():
        raise ValueError("Projeções incompletas.")
    for coluna, esperado in [("prob_campeao", 100), ("prob_g6_libertadores", 600), ("prob_rebaixamento", 400)]:
        valores = probs[coluna]
        if not valores.between(0, 100).all() or abs(valores.sum() - esperado) > 1.1:
            raise ValueError(f"Probabilidades inconsistentes: {coluna}")


def main():
    hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat()

    jogos = jogos_temporada()
    motivo = motivo_para_pular(jogos, jogos_salvos())
    if motivo is not None:
        print(f"Pulando coleta de {hoje}: {motivo}")
        return

    standings = buscar("standings")
    tabela = classificacao_atual(standings)
    probs = simular(tabela, jogos)
    validar_dados(tabela, jogos, probs)

    (PASTA / "classificacao").mkdir(parents=True, exist_ok=True)
    (PASTA / "probabilidades").mkdir(parents=True, exist_ok=True)
    tabela.to_csv(PASTA / "classificacao" / f"{hoje}.csv", index=False)
    probs.to_csv(PASTA / "probabilidades" / f"{hoje}.csv", index=False)
    jogos.to_csv(PASTA / "jogos.csv", index=False)
    salvar_metadados_clubes(standings)

    # histórico acumulado: uma linha por time por dia (base para gráficos)
    historico = PASTA / "historico_probabilidades.csv"
    novo = probs.assign(data=hoje)
    if historico.exists():
        antigo = pd.read_csv(historico)
        novo = pd.concat([antigo[antigo["data"] != hoje], novo], ignore_index=True)
    novo.to_csv(historico, index=False)

    print(f"Coleta de {hoje}: {len(tabela)} times, "
          f"{(jogos['status'] != 'FINISHED').sum()} jogos restantes simulados.")
    print(probs.to_string(index=False))


if __name__ == "__main__":
    main()
