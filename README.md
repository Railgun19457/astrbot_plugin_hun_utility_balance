# HNU 水电费查询

![:name](https://count.getloli.com/@hnu_balance?name=hnu_balance&theme=miku&padding=7&offset=0&align=top&scale=1&pixelated=1&darkmode=auto)

AstrBot 插件：查询海南大学水电费余额，并按配置定时检测低余额提醒。需要 AstrBot 4.30.0 或更高版本。

插件通过 [hnu-utility-balance](https://pypi.org/project/hnu-utility-balance/) 查询学校接口。AstrBot 安装插件时会安装该依赖。

## 功能概览

| 能力 | 说明 |
| --- | --- |
| 指令查询 | 发送 `/水电查询` 获取最新余额数据 |
| LLM 工具 | 通过 `query_hnu_utility_balance` 让模型主动查询水电费余额 |
| 自动检测 | 按配置频率定时查询余额 |
| 低余额提醒 | 配置多条提醒规则，余额低于阈值时自动通知指定会话 |
| WebUI 页面 | 在 AstrBot Dashboard 中查看余额、水电使用曲线和充值记录 |

## WebUI 页面

插件自带一个 Dashboard 可视化页面（风格与 AstrBot 4.30 统计页保持一致），在 WebUI 侧边栏或插件详情页打开「水电费查询」视图即可使用，包含两个页签：

| 页签 | 说明 |
| --- | --- |
| 总览 | 展示照明 / 空调 / 水表 / 热水余额卡片、电量式余额走势曲线（近 7 / 30 / 90 天切换，消费蓝降、充值绿升）、区间用量汇总与充值明细，以及账户信息和自动检测配置 |
| 充值记录 | 查看照明充值 / 空调充值 / 水费充值和用水明细，支持自动去重、翻页与合计统计 |

余额曲线由本地余额快照与学校上游充值记录共同构建：每次指令查询、自动检测、LLM 调用或页面刷新成功后都会为已配置账号保存一条余额快照（保留最近 365 天，最多 5000 条），充值跃升点与充值记录来自学校接口。

## 使用方式

| 方式 | 说明 |
| --- | --- |
| `/水电查询` | 立即从接口获取最新余额数据，并刷新自动检测周期 |
| LLM 自然语言调用 | 启用 `enable_llm_tool` 后，LLM 可主动查询余额 |

## 配置项

### 基础配置

| 配置项 | 说明 |
| --- | --- |
| `openid` | 海南大学水电费小程序的 openId，可参考 [hnu-utility-balance](https://github.com/Railgun19457/hnu-utility-balance) 的脚本获取 |
| `enable_auto_check` | 是否启用自动检测 |
| `check_interval_minutes` | 检测频率，单位分钟 |
| `enable_llm_tool` | 是否注册 `query_hnu_utility_balance` LLM 工具（使用 `FunctionTool` 注册） |

### 显示配置

| 配置项 | 说明 |
| --- | --- |
| `query_display_items` | `/水电查询` 返回显示项，可独立控制 `姓名`、`学校`、`楼栋`、`房间`、`热水余额`、`照明`、`空调`、`水表`、`检测提示` 是否显示 |

### 提醒配置

| 字段 | 说明 |
| --- | --- |
| `fee_type` | 检测费用种类，支持 `照明`、`空调`、`水表`、`热水` |
| `threshold` | 提醒阈值（元），余额小于或等于该值时触发提醒 |
| `session_umo` | 提醒目标会话 UMO 列表；可在目标会话发送 `/sid` 获取 |

## 行为说明

- 发送 `/水电查询` 时会立即从接口获取最新余额数据，同时把下一次自动检测时间更新为当前时间之后的一个检测周期。
- 启用 `enable_llm_tool` 后，LLM 工具会使用配置中的 `openid` 查询余额，返回内容同样受 `query_display_items` 控制。工具以 `FunctionTool` 类形式注册，便于后续扩展更多工具。
- 自动提醒对同一条规则会做简单去重：余额持续低于阈值时只提醒一次；恢复到阈值以上后再次低于阈值会重新提醒。
