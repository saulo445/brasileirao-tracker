# ⚽ brasileirao-tracker

Coleta **diária e automática** da classificação do Brasileirão Série A e estimativa das chances de cada time ser **campeão**, terminar no **G6** ou ser **rebaixado (Z4)**.

A coleta é agendada diariamente no **GitHub Actions**, às 06:07 (horário de Brasília). O serviço pode executar com atraso. O workflow busca os dados, simula o restante da temporada, valida os resultados e registra os CSVs no repositório.

**[Abrir o painel ao vivo](https://saulo445.github.io/brasileirao-tracker/dashboard/)**

Os dados são atualizados todo dia pelo GitHub Actions.

## Como funciona

```
football-data.org (API)  →  src/coletar.py  →  src/simulacao.py  →  data/*.csv  →  commit automático
        ↑                                                                               │
        └──────────────────────── GitHub Actions (cron diário) ─────────────────────────┘
```

1. **Coleta:** `coletar.py` busca a classificação e todos os jogos da temporada na API.
2. **Força dos times:** para cada time, calcula ataque e defesa em casa e fora a partir dos gols marcados e sofridos até agora (com uma suavização pela média da liga, para não exagerar com poucos jogos).
3. **Simulação de Monte Carlo:** o placar de cada jogo que falta é sorteado com a **distribuição de Poisson**, e o campeonato é simulado **10.000 vezes**.
4. **Probabilidades:** conta em quantas simulações cada time terminou em 1º, no G6 ou no Z4. O desempate aproxima o regulamento: pontos, vitórias, saldo, gols pró e sorteio; critérios adicionais não são implementados.

Fora da temporada, o workflow não grava nada: ele só verifica o calendário e para enquanto a temporada estiver encerrada ou ainda houver menos de 10 jogos finalizados. A coleta volta sozinha assim que a nova temporada tiver pelo menos 10 jogos disputados.

## Dashboard interativo

**[Abrir o painel ao vivo](https://saulo445.github.io/brasileirao-tracker/dashboard/)**

A interface em `dashboard/index.html` consome o histórico de probabilidades, com filtros por data e equipe, indicadores, gráfico histórico e tabela ordenável. O painel separa o histórico por temporada (ano). O GitHub Pages publica a partir da branch `main`.

## Escudos dos clubes

O pipeline extrai os metadados de clubes do retorno de `standings`, sem outra chamada à API, e publica `data/clubes.json`. A interface usa emblemas ilustrativos quando o arquivo ou a imagem está indisponível. Para exibir escudos reais, registre o ID do clube e a referência da autorização em `config/escudos_autorizados.json` (objeto JSON, inicialmente vazio). Após a próxima coleta, a URL HTTPS do escudo autorizado será publicada. As marcas pertencem aos respectivos titulares; consulte os [termos da Football-Data](https://www.football-data.org/terms).

## Qualidade dos dados

Antes de salvar os CSVs, o pipeline verifica equipes únicas, calendário de 380 partidas, placares completos para jogos finalizados e consistência das probabilidades agregadas (100% título, 600% G6 e 400% Z4, com tolerância de arredondamento).

## Dados gerados

| Arquivo | Conteúdo |
|---|---|
| `data/classificacao/AAAA-MM-DD.csv` | Tabela oficial do dia |
| `data/probabilidades/AAAA-MM-DD.csv` | % campeão, % G6, % rebaixamento, pontos e posição esperados |
| `data/historico_probabilidades.csv` | Todas as datas juntas (base para gráficos de evolução) |
| `data/jogos.csv` | Jogos da temporada (realizados e restantes) |

## Rodar localmente

Para testar o dashboard localmente, na raiz do repositório:

```bash
python -m http.server 8000
```

Abra `http://localhost:8000/dashboard/`.

```bash
pip install -r requirements.txt
export FOOTBALL_API_KEY="sua_chave"   # chave gratuita em football-data.org
python src/coletar.py
```

## Limitações

O modelo é **simples de propósito**: usa só gols marcados e sofridos. Ele não considera lesões, troca de técnico, elenco, calendário ou motivação. Por isso os números são **estimativas**, não previsões garantidas. G6 representa posição entre os seis primeiros, não vaga oficial na Libertadores. Ainda não há backtest que demonstre calibração ou precisão histórica.

## Tecnologias

Python · pandas · NumPy · API REST · GitHub Actions (cron) · GitHub Secrets

---
Dados: [football-data.org](https://www.football-data.org)
