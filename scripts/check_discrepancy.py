from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import requests
from plotly.subplots import make_subplots

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(dotenv_path=None) -> bool:
        path = Path(dotenv_path) if dotenv_path else Path(".env")
        if not path.exists():
            return False
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
        return True


ROOT_DIR = Path(__file__).resolve().parent
load_dotenv(ROOT_DIR / ".env")

ATHLETE_ID = os.getenv("INTERVALS_ATHLETE_ID") or os.getenv("ATHLETE_ID")
API_KEY = os.getenv("INTERVALS_API_KEY") or os.getenv("API_KEY")

LOOKBACK_DAYS = 90
OLDEST_DATE = (date.today() - timedelta(days=LOOKBACK_DAYS)).isoformat()
NEWEST_DATE = date.today().isoformat()
OUTPUT_PATH = ROOT_DIR / "data" / "inbox" / "fitness_audit.html"

# TSB zones: (y0, y1, fill_color, label, text_color)
TSB_ZONES = [
    (-30, -10, "rgba(220, 50,  50,  0.15)", "Fatigue élevée",   "#E05050"),
    (-10,   0, "rgba(220, 140, 30,  0.15)", "Fatigue modérée",  "#E09030"),
    (  0,  15, "rgba(60,  200, 80,  0.15)", "Zone optimale",    "#3CC050"),
    ( 15,  25, "rgba(60,  120, 220, 0.15)", "Très frais",       "#4090DC"),
]


def fetch_wellness() -> list[dict]:
    url = f"https://intervals.icu/api/v1/athlete/{ATHLETE_ID}/wellness"
    try:
        resp = requests.get(
            url,
            auth=("API_KEY", API_KEY),
            params={"oldest": OLDEST_DATE, "newest": NEWEST_DATE},
            timeout=15,
        )
        resp.raise_for_status()
    except requests.ConnectionError as exc:
        raise SystemExit(f"Connexion impossible à Intervals.icu : {exc}") from exc
    except requests.HTTPError as exc:
        raise SystemExit(f"Erreur HTTP {resp.status_code} : {resp.text}") from exc
    return resp.json()


def build_dataframe(data: list[dict]) -> pd.DataFrame:
    records = []
    for entry in data:
        ctl = entry.get("ctl")
        atl = entry.get("atl")
        tsb = round(float(ctl) - float(atl), 2) if ctl is not None and atl is not None else None
        records.append({
            "Date": entry.get("id"),
            "CTL":  round(float(ctl), 2) if ctl is not None else None,
            "ATL":  round(float(atl), 2) if atl is not None else None,
            "TSB":  tsb,
        })
    df = pd.DataFrame(records).dropna(subset=["CTL"])
    df["Date"] = pd.to_datetime(df["Date"])
    return df.sort_values("Date").reset_index(drop=True)


def build_figure(df: pd.DataFrame) -> go.Figure:
    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.10,
        subplot_titles=(
            "CTL & ATL — Charge d'entraînement",
            "TSB — Forme / Fatigue",
        ),
        row_heights=[0.55, 0.45],
    )

    # ── Subplot 1 : CTL (noir) + ATL (rouge) ────────────────────────────────
    fig.add_trace(
        go.Scatter(
            x=df["Date"], y=df["CTL"],
            name="CTL — Fitness",
            line=dict(color="#111111", width=2.5),
            mode="lines",
        ),
        row=1, col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=df["Date"], y=df["ATL"],
            name="ATL — Fatigue",
            line=dict(color="#D93030", width=2.5),
            mode="lines",
        ),
        row=1, col=1,
    )

    # ── Subplot 2 : zones TSB (bandes colorées) + courbe TSB ────────────────
    for y0, y1, fill, label, _ in TSB_ZONES:
        fig.add_hrect(
            y0=y0, y1=y1,
            fillcolor=fill,
            line_width=0,
            annotation_text=label,
            annotation_position="top right",
            annotation_font_size=10,
            annotation_font_color="#555555",
            row=2, col=1,
        )

    fig.add_trace(
        go.Scatter(
            x=df["Date"], y=df["TSB"],
            name="TSB — Forme",
            line=dict(color="#2255CC", width=2),
            mode="lines",
            fill="tozeroy",
            fillcolor="rgba(34, 85, 200, 0.07)",
        ),
        row=2, col=1,
    )

    # Ligne zéro TSB
    fig.add_hline(
        y=0,
        line_dash="dot",
        line_color="rgba(0, 0, 0, 0.35)",
        line_width=1,
        row=2, col=1,
    )

    # ── Mise en page globale ─────────────────────────────────────────────────
    fig.update_layout(
        template="plotly_white",
        title=dict(
            text=f"Audit Fitness — Intervals.icu  ({OLDEST_DATE} → {NEWEST_DATE})",
            font=dict(size=15),
        ),
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=-0.12, xanchor="center", x=0.5),
        height=720,
        margin=dict(l=55, r=30, t=75, b=60),
        plot_bgcolor="#FAFAFA",
        paper_bgcolor="#FFFFFF",
    )

    fig.update_yaxes(
        range=[0, 80],
        title_text="Score",
        gridcolor="#EEEEEE",
        row=1, col=1,
    )
    fig.update_yaxes(
        range=[-32, 28],
        title_text="TSB",
        gridcolor="#EEEEEE",
        zeroline=False,
        row=2, col=1,
    )
    fig.update_xaxes(
        showgrid=True,
        gridcolor="#EEEEEE",
        title_text="Date",
        row=2, col=1,
    )

    return fig


def main() -> None:
    if not ATHLETE_ID or not API_KEY:
        raise SystemExit("Erreur : ATHLETE_ID / API_KEY manquants dans .env")

    print(f"Récupération des données du {OLDEST_DATE} au {NEWEST_DATE}…")
    data = fetch_wellness()

    if not data:
        raise SystemExit("Aucune donnée retournée par Intervals.icu.")

    df = build_dataframe(data)
    print(f"{len(df)} jours chargés.")

    print("\n=== 5 derniers jours ===")
    print(df.tail(5)[["Date", "CTL", "ATL", "TSB"]].to_string(index=False))

    fig = build_figure(df)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(str(OUTPUT_PATH))
    print(f"\nGraphique généré : {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
