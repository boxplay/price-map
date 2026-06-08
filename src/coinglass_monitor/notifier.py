from __future__ import annotations

import base64
from collections import defaultdict
import hashlib
import hmac
import json
import time
from urllib.parse import quote_plus
from urllib.request import Request, urlopen


def build_dingtalk_message(runs, evaluations, closed_trades):
    lines = ["市场监控简报"]
    for run in runs:
        symbol = run["symbol"]
        snapshot = run.get("snapshot", {})
        two_hour = run["prediction"]["2h"]
        one_hour = run["prediction"].get("1h", {})
        four_hour = run["prediction"].get("4h", {})
        probabilities = two_hour.get("probabilities", {})
        lines.append("")
        lines.append(f"【{symbol}】")
        lines.append(f"2h 主判断：{_main_judgement(two_hour)}")
        lines.append(f"现价：{run['price']:.4f}")
        lines.append(
            "概率分布："
            f"上涨 {probabilities.get('up', 0.0) * 100:.1f}% / "
            f"下跌 {probabilities.get('down', 0.0) * 100:.1f}% / "
            f"震荡 {probabilities.get('range', 0.0) * 100:.1f}%"
        )
        lines.append(
            "1h/4h 参考："
            f"{_direction_label(one_hour.get('direction', 'range'))} / "
            f"{_direction_label(four_hour.get('direction', 'range'))}"
        )
        lines.append(
            "关键位："
            f"2h 上看 {two_hour.get('bullish_target', run['price']):.4f}，"
            f"下看 {two_hour.get('bearish_target', run['price']):.4f}"
        )
        lines.append(
            "指标概览："
            f"持仓量 {snapshot.get('open_interest', 0.0):,.0f}，"
            f"15m OI变化 {snapshot.get('open_interest_change_pct', 0.0):.2f}% ，"
            f"多空比 {snapshot.get('long_short_ratio', 0.0):.2f}，"
            f"资金费率 {snapshot.get('funding_rate', 0.0):.4f}"
        )
        lines.append(f"清算压力：{_liquidation_summary(snapshot)}")
        if run.get("summary"):
            lines.append(f"结论：{run['summary']}")
    open_trades = [run.get("trade") for run in runs if run.get("trade") is not None]
    if open_trades:
        lines.append("")
        lines.append("模拟开仓")
        for trade in open_trades:
            lines.append(
                f"{trade['symbol']} 开{'多' if trade['direction'] == 'up' else '空'}："
                f"开仓价 {trade['entry_price']:.4f}，"
                f"目标 {trade['target_price']:.4f}，"
                f"止损 {trade['stop_loss']:.4f}，"
                f"杠杆 {trade['leverage']}x"
            )
    latest_by_symbol = {}
    stats_by_horizon = defaultdict(lambda: defaultdict(lambda: {"total": 0, "success": 0}))
    for evaluation in evaluations:
        variant = evaluation.get("variant", "final")
        key = (evaluation["symbol"], evaluation["horizon"], variant)
        latest_by_symbol[key] = evaluation
        horizon_stats = stats_by_horizon[evaluation["horizon"]][variant]
        horizon_stats["total"] += 1
        if evaluation["direction_correct"]:
            horizon_stats["success"] += 1

    if latest_by_symbol:
        lines.append("")
        lines.append("最近一次复盘")
        for symbol, run in ((run["symbol"], run) for run in runs):
            latest = None
            for variant in ("final", "baseline"):
                latest = latest_by_symbol.get((symbol, "1h", variant))
                if latest is not None:
                    break
            if latest is None:
                matching = [item for key, item in latest_by_symbol.items() if key[0] == symbol]
                if not matching:
                    continue
                latest = matching[-1]
            lines.append(
                f"{symbol} 最近一次 {latest['horizon']} 复盘（{latest.get('variant', 'final')}）："
                f"方向{'正确' if latest['direction_correct'] else '错误'}，"
                f"目标{'达成' if latest['target_hit'] else '未达成'}，"
                f"概率评级：{latest['probability_grade']}，"
                f"收盘：{latest.get('close_price', 0):.4f}"
            )

    if stats_by_horizon:
        lines.append("")
        lines.append("历史复盘汇总")
        for horizon in sorted(stats_by_horizon):
            for variant in ("baseline", "final"):
                variant_stats = stats_by_horizon[horizon].get(variant)
                if not variant_stats:
                    continue
                total = variant_stats["total"]
                success = variant_stats["success"]
                failure = total - success
                success_rate = (success / total) * 100 if total else 0.0
                failure_rate = (failure / total) * 100 if total else 0.0
                lines.append(
                    f"{horizon} {variant}：成功率 {success_rate:.1f}% ({success}/{total})，"
                    f"失败率 {failure_rate:.1f}% ({failure}/{total})"
                )
    if closed_trades:
        lines.append("")
        lines.append("模拟平仓")
        for trade in closed_trades:
            lines.append(
                f"{trade['symbol']} {trade['status']}："
                f"离场价 {trade.get('exit_price', 0):.4f}，"
                f"原因 {trade.get('close_reason', '')}"
            )
    return "\n".join(lines)


def _direction_label(direction: str) -> str:
    return {"up": "偏多", "down": "偏空", "range": "震荡"}.get(direction, "震荡")


def _main_judgement(horizon: dict[str, object]) -> str:
    direction = str(horizon.get("direction", "range"))
    bias_direction = str(horizon.get("bias_direction", direction))
    probabilities = horizon.get("probabilities", {})
    if direction == "range" and bias_direction in {"up", "down"}:
        return f"观望（当前{_direction_label(bias_direction)}，未达强信号阈值）"
    probability = float(probabilities.get(direction, 0.0)) * 100
    return f"{_direction_label(direction)} ({probability:.1f}%)"


def _liquidation_summary(snapshot: dict[str, object]) -> str:
    metadata = snapshot.get("metadata", {}) or {}
    totals = metadata.get("coinalyze_liquidation_totals", {}) or {}
    long_usd = float(totals.get("long_usd", 0.0))
    short_usd = float(totals.get("short_usd", 0.0))
    map_summary = metadata.get("liquidation_map_summary", {}) or {}
    if map_summary.get("max_cluster"):
        cluster = map_summary["max_cluster"]
        cluster_price = float(cluster[1]) if len(cluster) > 1 else 0.0
        cluster_strength = float(cluster[2]) if len(cluster) > 2 else 0.0
        return (
            f"图谱强清算带约在 {cluster_price:.4f}，"
            f"强度 {cluster_strength:.2f}；"
            f"近15m多头清算 {long_usd:,.0f}，空头清算 {short_usd:,.0f}"
        )
    if short_usd > long_usd:
        bias = "上方空头清算压力偏重"
    elif long_usd > short_usd:
        bias = "下方多头清算压力偏重"
    else:
        bias = "上下清算压力接近"
    return f"{bias}；近15m多头清算 {long_usd:,.0f}，空头清算 {short_usd:,.0f}"


class DingTalkNotifier:
    def __init__(self, webhook: str, secret: str = ""):
        self.webhook = webhook
        self.secret = secret

    def _build_webhook(self) -> str:
        if not self.secret:
            return self.webhook
        timestamp = str(round(time.time() * 1000))
        string_to_sign = f"{timestamp}\n{self.secret}".encode("utf-8")
        secret_enc = self.secret.encode("utf-8")
        sign = quote_plus(base64.b64encode(hmac.new(secret_enc, string_to_sign, digestmod=hashlib.sha256).digest()))
        separator = "&" if "?" in self.webhook else "?"
        return f"{self.webhook}{separator}timestamp={timestamp}&sign={sign}"

    def send_text(self, message: str, opener=urlopen) -> None:
        if not self.webhook:
            return
        payload = json.dumps({"msgtype": "text", "text": {"content": message}}).encode("utf-8")
        request = Request(self._build_webhook(), data=payload, headers={"Content-Type": "application/json"})
        with opener(request, timeout=15) as response:
            response_payload = json.loads(response.read().decode("utf-8"))
        errcode = int(response_payload.get("errcode", -1))
        if errcode != 0:
            errmsg = response_payload.get("errmsg", "unknown error")
            raise RuntimeError(f"DingTalk send failed: errcode={errcode} errmsg={errmsg}")
