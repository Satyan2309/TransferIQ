from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from api.db import get_db
from api.services.analytics_service import _clean_scalar, _get_scouting_df


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class WorkspaceService:
    """Manages per-user watchlists, scouting notes, and prediction history."""

    def get_watchlist(self, user_id: int) -> list[dict[str, Any]]:
        with get_db() as conn:
            rows = conn.execute(
                """
                SELECT player_id, notes, target_price, created_at
                FROM watchlist
                WHERE user_id = ?
                ORDER BY created_at DESC
                """,
                (user_id,),
            ).fetchall()

        if not rows:
            return []

        saved_map = {int(r["player_id"]): dict(r) for r in rows}
        scouting = _get_scouting_df()
        matched = scouting[scouting["player_id"].isin(saved_map.keys())]
        matched_map = {int(r["player_id"]): r for _, r in matched.iterrows()}

        items: list[dict[str, Any]] = []
        for pid, meta in saved_map.items():
            row = matched_map.get(pid)
            if row is None:
                continue
            items.append(
                {
                    "player_id": pid,
                    "player_name": _clean_scalar(row.get("player_name")),
                    "player_image_url": _clean_scalar(row.get("player_image_url")),
                    "current_club_name": _clean_scalar(row.get("current_club_name")),
                    "position": _clean_scalar(row.get("main_position") or row.get("position")),
                    "main_position_group": _clean_scalar(row.get("main_position_group")),
                    "age_years": _clean_scalar(row.get("age_years")),
                    "latest_market_value": _clean_scalar(row.get("latest_market_value")),
                    "scouting_score": _clean_scalar(row.get("scouting_score")),
                    "contract_expires": _clean_scalar(row.get("contract_expires")),
                    "notes": meta["notes"],
                    "target_price": meta["target_price"],
                    "saved_at": meta["created_at"],
                }
            )
        return items

    def get_watchlist_ids(self, user_id: int) -> list[int]:
        with get_db() as conn:
            rows = conn.execute(
                "SELECT player_id FROM watchlist WHERE user_id = ?",
                (user_id,),
            ).fetchall()
        return [int(r["player_id"]) for r in rows]

    def upsert_watchlist(
        self,
        user_id: int,
        player_id: int,
        notes: str | None = None,
        target_price: float | None = None,
    ) -> dict[str, Any]:
        now = _utc_now_iso()
        clean_notes = notes.strip()[:500] if notes and notes.strip() else None
        with get_db() as conn:
            conn.execute(
                """
                INSERT INTO watchlist (user_id, player_id, notes, target_price, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id, player_id) DO UPDATE SET
                    notes = COALESCE(excluded.notes, watchlist.notes),
                    target_price = COALESCE(excluded.target_price, watchlist.target_price)
                """,
                (user_id, player_id, clean_notes, target_price, now),
            )
        return {
            "player_id": player_id,
            "notes": clean_notes,
            "target_price": target_price,
            "saved": True,
        }

    def remove_watchlist(self, user_id: int, player_id: int) -> None:
        with get_db() as conn:
            conn.execute(
                "DELETE FROM watchlist WHERE user_id = ? AND player_id = ?",
                (user_id, player_id),
            )

    def log_prediction(
        self,
        user_id: int,
        prediction: dict[str, Any],
        player_name: str | None = None,
    ) -> None:
        now = _utc_now_iso()
        if not player_name:
            scouting = _get_scouting_df()
            match = scouting[scouting["player_id"] == prediction["player_id"]]
            if not match.empty:
                player_name = _clean_scalar(match.iloc[0].get("player_name"))

        with get_db() as conn:
            conn.execute(
                """
                INSERT INTO prediction_logs (
                    user_id, player_id, player_name, prediction_date,
                    current_market_value, predicted_market_value,
                    percentage_change, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    int(prediction["player_id"]),
                    player_name,
                    str(prediction["prediction_date"]),
                    float(prediction["current_market_value"]),
                    float(prediction["predicted_market_value"]),
                    prediction.get("percentage_change"),
                    now,
                ),
            )

    def get_prediction_history(
        self, user_id: int, limit: int = 25
    ) -> list[dict[str, Any]]:
        with get_db() as conn:
            rows = conn.execute(
                """
                SELECT id, player_id, player_name, prediction_date,
                       current_market_value, predicted_market_value,
                       percentage_change, created_at
                FROM prediction_logs
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_user_summary(self, user_id: int) -> dict[str, Any]:
        with get_db() as conn:
            wl = conn.execute(
                "SELECT COUNT(*) AS cnt FROM watchlist WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            preds = conn.execute(
                "SELECT COUNT(*) AS cnt, MAX(created_at) AS latest FROM prediction_logs WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        return {
            "watchlist_count": int(wl["cnt"]) if wl else 0,
            "predictions_count": int(preds["cnt"]) if preds else 0,
            "last_prediction_at": preds["latest"] if preds else None,
        }


workspace_service = WorkspaceService()

