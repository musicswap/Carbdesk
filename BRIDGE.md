# CarbDesk 与 1RWA 的交接

项目目标仓库为独立私有的 `musicswap/carbdesk`。CarbDesk 保存报道与来源，1RWA 独立管理资产。两端按事件编号交换关联建议和回执，不共享数据库。这里演练的是 CarbDesk 提出的第一版接口，等待对方核对。服务只监听本机，当前收件人和回执都由本机模拟。

## 两分钟走查

1. 启动后到编辑台载入 CD-HK24，生成待审稿。在「1RWA 研究台」刷新，核对事件、项目号和来源。
2. 模拟接收或退回并刷新，确认状态保留。接收只确认对方收到了关联建议，资产阶段和读者页面保持不变。
3. 保存新版本再复核生成，旧版退出有效清单。撤回最新版后刷新研究台，清单里应找不到该稿件。已存档回执保留备查。
4. 导入 fixtures/sector.draft.json，复核并生成，确认行业统计稿只产生四种文稿，不产生任何资产。

## 本机接口

只有编辑端提供这些路径。请求体使用 JSON，写入时附编辑端同源 Origin 与 /api/workspace 当前返回的 csrf 值作为 X-CarbDesk-Token。生产接入前需要独立服务身份、用途授权与权限范围。禁止对外暴露本机端口。

| 操作 | 约定 |
| --- | --- |
| GET /api/1rwa/events | 返回 schema 为 carbdesk.1rwa.v1 的对象，events 为完整有效清单，含已处理回执。已撤回、失权、被新版代替或无项目关联的稿件不出现。 |
| POST /api/1rwa/receipt | 提交 event_id 和 status，可附 note（最多 240 字）。状态可选 accepted 或 rejected。返回 receipt 和 duplicate。 |
| GET /api/desk | 研究台使用同一有效清单。内部研究、定价、完整稿件、交易草案及日志均不进入事件接口。 |

示例回执请求

```json
{"event_id":"CD-HK24:RW-HK24:v1","status":"accepted","note":"已核对项目编号"}
```

事件包含 article_id、asset_id、version、stage、source、event_id、action 和回执信息。apply_stage、include_in_aum、auto_publish 始终为 false。状态初始为 pending。相同回执重试返回原时间且 duplicate 为 true。相同事件内容冲突返回 409，不存在或失效返回 404，字段错误返回 400。只有成功且格式正确的完整清单可用于对账，网络失败不能解释成撤回。

## 上线前还缺什么

对接双方需先核对真实字段、用途许可、鉴权、撤回通知、失败重试与审计。模拟数据和真实数据须分离。当前没有外发能力，也无法远程撤销已被复制的数据。不要将任何私密合同或真实交易信息填入本机演练环境。
