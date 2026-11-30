"""Balance snapshot history used by the plugin WebUI page.

The upstream APIs only expose the current balance, so the usage curve is
derived from local snapshots that are recorded every time the plugin queries
the service (manual command, auto check or LLM tool call). Daily consumption
is the positive difference between two consecutive snapshots of the same fee
type; a growing balance is treated as a recharge event.
"""

from __future__ import annotations

import json
import os
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from astrbot.api import logger

FEE_FIELDS = ("light", "ac", "water", "hot_water")
HISTORY_MAX_SNAPSHOTS = 5000
HISTORY_RETENTION_DAYS = 365
SNAPSHOT_MIN_INTERVAL_SECONDS = 30


def _local_datetime(timestamp: float) -> datetime:
    """Convert an epoch timestamp to a local timezone-aware datetime."""
    return datetime.fromtimestamp(timestamp, tz=UTC).astimezone()


class SnapshotHistory:
    """Persist balance snapshots and compute daily usage series.

    Args:
        path: JSON file used to persist the snapshot history.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._snapshots: list[dict[str, Any]] = self._load()

    def _load(self) -> list[dict[str, Any]]:
        if not self._path.exists():
            return []
        try:
            with self._path.open(encoding="utf-8") as f:
                payload = json.load(f)
            raw = payload.get("snapshots", []) if isinstance(payload, dict) else []
            return [snapshot for snapshot in raw if isinstance(snapshot, dict)]
        except Exception:  # noqa: BLE001
            logger.exception("[HNUUtilityBalance] 加载余额历史失败。")
            corrupt_path = self._path.with_name(f"{self._path.name}.corrupt")
            try:
                os.replace(self._path, corrupt_path)
            except OSError:
                pass
            return []

    def record(self, result: dict[str, Any], *, now: float | None = None) -> bool:
        """Record a balance snapshot and persist it.

        Snapshots recorded within the merge window replace the previous one so
        that repeated manual queries do not flood the history.

        Args:
            result: Balance result from the upstream query.
            now: Snapshot timestamp (epoch seconds); defaults to the current time.

        Returns:
            True when a snapshot was stored.
        """
        timestamp = now if now is not None else time.time()
        snapshot = {"t": timestamp}
        for fee in FEE_FIELDS:
            snapshot[fee] = self._amount(result, fee)

        if (
            self._snapshots
            and timestamp - self._snapshots[-1]["t"] < SNAPSHOT_MIN_INTERVAL_SECONDS
        ):
            latest = self._snapshots[-1]
            latest["t"] = timestamp
            for fee in FEE_FIELDS:
                if snapshot[fee] is not None:
                    latest[fee] = snapshot[fee]
        else:
            self._snapshots.append(snapshot)
            self._prune()
        self._save()
        return True

    def summary(self) -> dict[str, Any]:
        """Return lightweight metadata about the stored history.

        Returns:
            A dict with the snapshot count and the first/last timestamp.
        """
        if not self._snapshots:
            return {"snapshots": 0}
        return {
            "snapshots": len(self._snapshots),
            "first_at": self._snapshots[0]["t"],
            "last_at": self._snapshots[-1]["t"],
        }

    def daily_usage(
        self,
        fee: str,
        days: int,
        *,
        upstream_recharges: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Compute per-day consumption and recharge events for one fee type.

        When ``upstream_recharges`` is supplied, recharge bars and totals come
        directly from the official recharge records and balance jumps are
        reconciled against them so consumption during a recharge interval is
        recovered instead of cancelled out. When ``upstream_recharges`` is
        ``None``, recharges fall back to snapshot balance increases.

        Args:
            fee: One of the :data:`FEE_FIELDS` keys.
            days: Number of trailing calendar days to include (inclusive of latest).
            upstream_recharges: Optional list of normalized recharge records
                (each containing ``time`` and ``amount``) for ``fee``.

        Returns:
            A dict with the daily series, totals and the recharge events.
        """
        use_upstream = upstream_recharges is not None
        empty = {
            "balance_series": [],
            "historical_recharges": [],
            "range_start": None,
            "range_end": None,
            "total": 0.0,
            "active_days": 0,
            "max_day": 0.0,
            "recharges": [],
            "recharge_total": 0.0,
            "first_at": None,
        }
        if fee not in FEE_FIELDS:
            return empty

        end_ts = float(self._snapshots[-1]["t"]) if self._snapshots else time.time()
        end_dt = _local_datetime(end_ts)
        end_date = end_dt.date()
        start_date = end_date - timedelta(days=days - 1)
        start_date_str = start_date.strftime("%Y-%m-%d")
        end_date_str = end_date.strftime("%Y-%m-%d")
        start = datetime.combine(
            start_date,
            datetime.min.time(),
            tzinfo=end_dt.tzinfo,
        ).timestamp()

        buckets: dict[str, float] = {}
        recharge_buckets: dict[str, float] = {}
        parsed_recharges: list[list[Any]] = []

        if use_upstream:
            time_formats = (
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M",
                "%Y-%m-%d",
                "%Y/%m/%d %H:%M:%S",
                "%Y/%m/%d",
            )
            for item in upstream_recharges or []:
                if not isinstance(item, dict):
                    continue
                try:
                    amount = round(float(item.get("amount") or 0), 4)
                except (TypeError, ValueError):
                    continue
                if amount <= 0:
                    continue
                raw_time = str(item.get("time") or "").strip()
                if not raw_time:
                    continue
                parsed_dt: datetime | None = None
                for fmt in time_formats:
                    try:
                        parsed_dt = datetime.strptime(raw_time, fmt).replace(
                            tzinfo=end_dt.tzinfo
                        )
                        break
                    except ValueError:
                        continue
                if parsed_dt is None:
                    try:
                        iso_dt = datetime.fromisoformat(raw_time)
                        parsed_dt = (
                            iso_dt.astimezone(end_dt.tzinfo)
                            if iso_dt.tzinfo is not None
                            else iso_dt.replace(tzinfo=end_dt.tzinfo)
                        )
                    except ValueError:
                        continue
                parsed_recharges.append([parsed_dt.timestamp(), amount, False])
                day_key = parsed_dt.strftime("%Y-%m-%d")
                if start_date_str <= day_key <= end_date_str:
                    recharge_buckets[day_key] = round(
                        recharge_buckets.get(day_key, 0.0) + amount, 4
                    )
            parsed_recharges.sort(key=lambda entry: entry[0])

        # Build the full chronological balance timeline first so clipping to any
        # trailing window (7 / 30 / 90 days) stays monotonic and accurate.
        valid_snaps: list[tuple[float, float]] = []
        for current in self._snapshots:
            current_val = current.get(fee)
            if current_val is None:
                continue
            valid_snaps.append((float(current["t"]), float(current_val)))

        if not valid_snaps and not recharge_buckets:
            return empty

        full_timeline: list[dict[str, Any]] = []
        if valid_snaps:
            first_ts, first_bal = valid_snaps[0]
            full_timeline.append(
                {
                    "t": first_ts,
                    "balance": round(first_bal, 4),
                    "recharge": 0.0,
                }
            )
            previous_ts, previous_amount = first_ts, first_bal

            for current_ts, current_amount in valid_snaps[1:]:
                if current_ts < previous_ts:
                    continue
                delta = previous_amount - current_amount
                if delta < 0:
                    increase = round(-delta, 4)
                    matched_events: list[tuple[float, float]] = []
                    if use_upstream:
                        matched_sum = 0.0
                        for entry in parsed_recharges:
                            if entry[2]:
                                continue
                            if previous_ts - 300 <= entry[0] <= current_ts + 300:
                                entry[2] = True
                                matched_sum += entry[1]
                                matched_events.append((entry[0], entry[1]))
                        if matched_sum < increase:
                            for entry in reversed(parsed_recharges):
                                if entry[2]:
                                    continue
                                if previous_ts - 86400 <= entry[0] < previous_ts - 300:
                                    entry[2] = True
                                    matched_sum += entry[1]
                                    matched_events.append((entry[0], entry[1]))
                                    if matched_sum >= increase:
                                        break
                    else:
                        matched_sum = increase
                        day_key = _local_datetime(current_ts).strftime("%Y-%m-%d")
                        if start_date_str <= day_key <= end_date_str:
                            recharge_buckets[day_key] = round(
                                recharge_buckets.get(day_key, 0.0) + increase, 4
                            )

                    recharge_amt = round(matched_sum if matched_events else increase, 4)
                    in_interval = [
                        ev for ev in matched_events if previous_ts < ev[0] < current_ts
                    ]
                    if in_interval and current_ts > previous_ts:
                        jump_ts = max(ev[0] for ev in in_interval)
                        used = max(0.0, previous_amount + recharge_amt - current_amount)
                        ratio = min(
                            0.99,
                            max(
                                0.01,
                                (jump_ts - previous_ts) / (current_ts - previous_ts),
                            ),
                        )
                        bal_before = round(max(0.0, previous_amount - used * ratio), 4)
                        bal_after = round(bal_before + recharge_amt, 4)
                        full_timeline.append(
                            {
                                "t": jump_ts,
                                "balance": bal_before,
                                "recharge": 0.0,
                            }
                        )
                        full_timeline.append(
                            {
                                "t": jump_ts,
                                "balance": bal_after,
                                "recharge": recharge_amt,
                                "before": bal_before,
                            }
                        )
                        full_timeline.append(
                            {
                                "t": current_ts,
                                "balance": round(current_amount, 4),
                                "recharge": 0.0,
                            }
                        )
                    else:
                        used = max(0.0, previous_amount + recharge_amt - current_amount)
                        bal_before = round(max(0.0, previous_amount - used), 4)
                        if bal_before < previous_amount:
                            full_timeline.append(
                                {
                                    "t": current_ts,
                                    "balance": bal_before,
                                    "recharge": 0.0,
                                }
                            )
                        full_timeline.append(
                            {
                                "t": current_ts,
                                "balance": round(current_amount, 4),
                                "recharge": recharge_amt,
                                "before": bal_before,
                            }
                        )
                else:
                    full_timeline.append(
                        {
                            "t": current_ts,
                            "balance": round(current_amount, 4),
                            "recharge": 0.0,
                        }
                    )
                previous_ts, previous_amount = current_ts, current_amount

        # Clip the full timeline to [start, end_ts] with linear interpolation
        # at the left boundary so no out-of-range point can leak into the chart.
        balance_series: list[dict[str, Any]] = []
        if full_timeline:
            before_start: dict[str, Any] | None = None
            for pt in full_timeline:
                if pt["t"] < start:
                    before_start = pt
                    continue
                if not balance_series and before_start is not None and pt["t"] > start:
                    if pt["recharge"] <= 0:
                        span = pt["t"] - before_start["t"]
                        alpha = (start - before_start["t"]) / span if span > 0 else 1.0
                        interp_bal = round(
                            before_start["balance"]
                            + (pt["balance"] - before_start["balance"]) * alpha,
                            4,
                        )
                        balance_series.append(
                            {
                                "t": start,
                                "balance": interp_bal,
                                "recharge": 0.0,
                            }
                        )
                balance_series.append(pt)

        # Compute daily consumption by pro-rating each draining segment across
        # calendar days inside [start, end_ts].
        total = 0.0
        max_day = 0.0
        for idx in range(1, len(balance_series)):
            p1 = balance_series[idx - 1]
            p2 = balance_series[idx]
            if p2.get("recharge", 0.0) > 0:
                continue
            usage = p1["balance"] - p2["balance"]
            if usage <= 0:
                continue
            t1 = p1["t"]
            t2 = p2["t"]
            if t2 <= t1:
                day_key = _local_datetime(t2).strftime("%Y-%m-%d")
                buckets[day_key] = round(buckets.get(day_key, 0.0) + usage, 4)
                total += usage
                max_day = max(max_day, buckets[day_key])
                continue
            seg_duration = t2 - t1
            d_cursor = _local_datetime(t1).date()
            d_end = _local_datetime(t2).date()
            while d_cursor <= d_end:
                day_start_ts = datetime.combine(
                    d_cursor, datetime.min.time(), tzinfo=end_dt.tzinfo
                ).timestamp()
                day_end_ts = datetime.combine(
                    d_cursor + timedelta(days=1),
                    datetime.min.time(),
                    tzinfo=end_dt.tzinfo,
                ).timestamp()
                overlap = min(t2, day_end_ts) - max(t1, day_start_ts)
                if overlap > 0:
                    portion = usage * (overlap / seg_duration)
                    day_key = d_cursor.strftime("%Y-%m-%d")
                    buckets[day_key] = round(buckets.get(day_key, 0.0) + portion, 4)
                    total += portion
                    max_day = max(max_day, buckets[day_key])
                d_cursor += timedelta(days=1)

        # Collect upstream recharges inside [start, end_ts] that occurred before
        # the earliest recorded balance point so the chart can still mark them.
        earliest_balance_t = balance_series[0]["t"] if balance_series else end_ts + 1
        historical_recharges: list[dict[str, Any]] = []
        if use_upstream:
            for r_ts, r_amount, _ in parsed_recharges:
                if start <= r_ts < earliest_balance_t:
                    historical_recharges.append(
                        {
                            "t": r_ts,
                            "date": _local_datetime(r_ts).strftime("%Y-%m-%d"),
                            "amount": r_amount,
                        }
                    )

        first_at: float | None = valid_snaps[0][0] if valid_snaps else None

        # Downsample very dense balance histories while preserving endpoints
        # and every recharge jump (both pre-jump and post-jump vertices).
        max_balance_points = 240
        if len(balance_series) > max_balance_points:
            keep_indices: set[int] = {0, len(balance_series) - 1}
            for idx, pt in enumerate(balance_series):
                if pt.get("recharge", 0.0) > 0:
                    keep_indices.add(idx)
                    if idx > 0:
                        keep_indices.add(idx - 1)
            step = max(1, len(balance_series) // 100)
            for start_idx in range(0, len(balance_series), step):
                chunk = balance_series[start_idx : start_idx + step]
                if not chunk:
                    continue
                min_offset = min(range(len(chunk)), key=lambda i: chunk[i]["balance"])
                max_offset = max(range(len(chunk)), key=lambda i: chunk[i]["balance"])
                keep_indices.add(start_idx + min_offset)
                keep_indices.add(start_idx + max_offset)
            balance_series = [balance_series[idx] for idx in sorted(keep_indices)]

        active_days = len(buckets)
        recharges = [
            {"date": day, "value": round(value, 4)}
            for day, value in sorted(recharge_buckets.items())
        ]
        recharge_total = round(sum(recharge_buckets.values()), 4)
        return {
            "balance_series": balance_series,
            "historical_recharges": historical_recharges,
            "range_start": start,
            "range_end": end_ts,
            "total": round(total, 4),
            "active_days": active_days,
            "max_day": round(max_day, 4),
            "recharges": recharges,
            "recharge_total": recharge_total,
            "first_at": first_at,
        }

    @staticmethod
    def _amount(result: dict[str, Any], fee: str) -> float | None:
        if fee == "hot_water":
            val = result.get("balance")
            if val is None or val == "":
                return None
            return round(float(val), 4)
        item = result.get(fee)
        if not isinstance(item, dict):
            return None
        val = item.get("money")
        if val is None or val == "":
            return None
        return round(float(val), 4)

    def _prune(self) -> None:
        cutoff = time.time() - HISTORY_RETENTION_DAYS * 86400
        while self._snapshots and self._snapshots[0]["t"] < cutoff:
            self._snapshots.pop(0)
        while len(self._snapshots) > HISTORY_MAX_SNAPSHOTS:
            self._snapshots.pop(0)

    def _save(self) -> None:
        target = self._path
        temp_file = target.with_name(f"{target.name}.tmp")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with temp_file.open("w", encoding="utf-8") as f:
                json.dump(
                    {"version": 1, "snapshots": self._snapshots},
                    f,
                    ensure_ascii=False,
                )
            os.replace(temp_file, target)
        except Exception:  # noqa: BLE001
            logger.exception("[HNUUtilityBalance] 保存余额历史失败。")
            try:
                if temp_file.exists():
                    temp_file.unlink()
            except OSError:
                pass
