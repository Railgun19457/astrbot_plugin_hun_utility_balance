"""Backend API handlers for the plugin WebUI page."""

from __future__ import annotations

from typing import Any

from astrbot.api.web import error_response, json_response, request

from .history import FEE_FIELDS

PLUGIN_NAME = "astrbot_plugin_hun_utility_balance"

FEE_LABELS = {"light": "照明", "ac": "空调", "water": "水表", "hot_water": "热水"}
RECORD_KINDS = ("light", "ac", "water", "consume")


class HNUUtilityPageAPI:
    """Register and serve backend endpoints used by the Dashboard page."""

    def __init__(self, plugin: Any) -> None:
        self.plugin = plugin

    def register(self) -> None:
        """Register the backend APIs used by the plugin Dashboard page."""
        page_routes = [
            ("/page/state", self.page_state, ["GET"], "HNU utility page state"),
            ("/page/usage", self.page_usage, ["GET"], "HNU utility usage series"),
            (
                "/page/records",
                self.page_records,
                ["GET"],
                "HNU utility recharge / consume records",
            ),
            (
                "/page/refresh",
                self.page_refresh,
                ["POST"],
                "Refresh HNU utility balances",
            ),
        ]
        for route, handler, methods, description in page_routes:
            self.plugin.context.register_web_api(
                f"/{PLUGIN_NAME}{route}",
                handler,
                methods,
                description,
            )

    async def page_state(self) -> Any:
        """Return account, balances and history metadata for the page.

        Returns:
            A JSON response describing the current plugin state.
        """
        plugin = self.plugin
        openid = plugin._get_openid()
        if not openid:
            return json_response(
                {
                    "account": None,
                    "balances": [],
                    "config": plugin.page_config_summary(),
                    "history": plugin.history.summary(),
                    "error": "未配置 openid",
                }
            )

        result, err = await plugin.fetch_balance_snapshot()
        if err and result:
            err = f"{err}（显示上次成功查询的数据）"
        return json_response(
            {
                "account": self._account(result),
                "balances": self._balances(result),
                "config": plugin.page_config_summary(),
                "history": plugin.history.summary(),
                "error": err,
            }
        )

    async def page_usage(self) -> Any:
        """Return the daily usage series and recharges for one fee type.

        Query parameters:
            days: Number of trailing days (1-365, default 30).
            fee: Fee type key (light/ac/water/hot_water, default light).
        """
        days = request.query.get("days", 30, type=int)
        fee = request.query.get("fee", "light")
        days = max(1, min(365, days))
        if fee not in FEE_FIELDS:
            return error_response("invalid fee type")
        upstream_recharges = await self.plugin.fetch_fee_recharges(fee)
        data = self.plugin.history.daily_usage(
            fee,
            days,
            upstream_recharges=upstream_recharges,
        )
        return json_response(
            {
                "fee": fee,
                "label": FEE_LABELS.get(fee, fee),
                "days": days,
                **data,
            }
        )

    async def page_records(self) -> Any:
        """Return recharge or consume records fetched from the upstream APIs.

        Query parameters:
            type: Record kind (light/ac/water/consume, default light).
        """
        kind = request.query.get("type", "light")
        if kind not in RECORD_KINDS:
            return error_response("invalid record type")
        openid = self.plugin._get_openid()
        if not openid:
            return error_response("未配置 openid")

        items, err = await self.plugin.fetch_page_records(kind)
        return json_response({"kind": kind, "items": items, "error": err})

    async def page_refresh(self) -> Any:
        """Force a live balance refresh and clear the records cache."""
        result, err = await self.plugin.fetch_balance_snapshot(force=True)
        if err:
            return error_response(err)
        self.plugin.clear_page_records_cache()
        return json_response({"ok": True, "balances": self._balances(result)})

    @staticmethod
    def _account(result: dict[str, Any]) -> dict[str, Any]:
        return {
            "name": result.get("name") or "",
            "school": result.get("school") or "",
            "building": result.get("building") or "",
            "room": result.get("room") or "",
        }

    @staticmethod
    def _balances(result: dict[str, Any]) -> list[dict[str, Any]]:
        balances = []
        light = result.get("light") or {}
        ac = result.get("ac") or {}
        water = result.get("water") or {}
        balances.append(
            {
                "key": "light",
                "label": "照明",
                "money": light.get("money"),
                "quantity": light.get("kwh"),
                "unit": "度",
                "time": light.get("time") or "",
            }
        )
        balances.append(
            {
                "key": "ac",
                "label": "空调",
                "money": ac.get("money"),
                "quantity": ac.get("kwh"),
                "unit": "度",
                "time": ac.get("time") or "",
            }
        )
        balances.append(
            {
                "key": "water",
                "label": "水表",
                "money": water.get("money"),
                "quantity": water.get("tons"),
                "unit": "吨",
                "time": water.get("time") or "",
            }
        )
        balances.append(
            {
                "key": "hot_water",
                "label": "热水",
                "money": result.get("balance"),
                "quantity": None,
                "unit": "元",
                "time": "",
            }
        )
        return balances
