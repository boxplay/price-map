# Coinglass Market Monitor

## 功能概览

- 每 15 分钟抓取 `BTCUSDT / ETHUSDT / SOLUSDT`
- 主数据源：`Bybit -> Bitget`
- 衍生品增强：`Coinalyze`
- 可选增强：`CoinGlass`
- 可选 LLM 二次复核：方向修正、观望降级、交易 veto
- 本地落盘：`SQLite + JSON snapshots`
- 钉钉推送：30 分钟常规简报、强信号即时提醒、最近一次复盘、历史复盘汇总
- 模拟交易：100x，1% 保证金，2% 止损

## 必填配置

复制模板：

```bash
cp .env.example .env
```

至少填写这些字段：

- `COINALYZE_API_KEY`
- `DINGTALK_WEBHOOK`

如果钉钉机器人开启加签，还要填写：

- `DINGTALK_SECRET`

如果要启用 LLM 二次复核，还要填写：

- `LLM_ANALYSIS_ENABLED=true`
- `LLM_BASE_URL`
- `LLM_API_KEY`
- `LLM_MODEL`

通知节流相关默认值：

- `SUMMARY_INTERVAL_SECONDS=1800`
- `STRONG_SIGNAL_THRESHOLD=0.75`
- `STRONG_SIGNAL_COOLDOWN_SECONDS=900`

## 本地运行

运行测试：

```bash
PYTHONPATH=src .venv/bin/pytest -q
```

先跑一轮模拟数据：

```bash
PYTHONPATH=src .venv/bin/python -m coinglass_monitor.cli run-once --dry-run
```

跑一轮真实数据：

```bash
PYTHONPATH=src .venv/bin/python -m coinglass_monitor.cli run-once
```

本地持续运行：

```bash
PYTHONPATH=src .venv/bin/python -m coinglass_monitor.cli run-loop --interval-seconds 900
```

验证 Coinalyze key：

```bash
PYTHONPATH=src .venv/bin/python scripts/validate_coinalyze.py
```

## 服务器部署

建议直接用 Docker Compose。

### 1. 服务器准备

安装：

- `git`
- `docker`
- `docker compose`

### 2. 拉代码

```bash
git clone <your-repo-url> coinglass-market-monitor
cd coinglass-market-monitor
```

如果你是直接拷贝当前目录到服务器，也可以。

### 3. 配置环境变量

```bash
cp .env.example .env
```

检查并填写：

- `COINALYZE_API_KEY`
- `DINGTALK_WEBHOOK`
- `DINGTALK_SECRET`
- `LLM_ANALYSIS_ENABLED=true`
- `LLM_BASE_URL`
- `LLM_API_KEY`
- `LLM_MODEL=gpt-4o-mini`

### 4. 构建镜像

```bash
docker build -t coinglass-market-monitor:latest .
```

### 5. 启动服务

```bash
docker compose up -d
```

### 6. 查看日志

```bash
docker compose logs -f monitor
```

### 7. 停止服务

```bash
docker compose down
```

### 8. 更新后重启

```bash
git pull
docker compose build --no-cache
docker compose up -d
```

## 数据文件

- 数据库：`data/monitor.db`
- 快照目录：`data/snapshots/`

服务器迁移时，记得保留 `data/`，否则历史复盘和模拟交易记录会丢。

## 当前策略说明

- 规则层先生成 `baseline`
- LLM 二次复核生成 `final`
- 复盘会分开统计 `baseline / final`
- 模拟开仓默认只看 `final`
- 如果 LLM 给出 `trade_veto=true`，则不开户

## 推荐数据源优先级

1. `Bybit -> Bitget`：价格与 K 线
2. `Coinalyze`：持仓量、资金费率、多空比、清算历史
3. `CoinGlass`：可选清算图增强
4. `LLM reviewer`：二次方向判断与交易过滤
