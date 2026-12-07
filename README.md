# GitHub 关注动态采集器

为 wanglu2016 采集关注者公开活动，普通 Python，无需 AI API 或额外服务器。每天采集两次。ChatGPT 读取候选后再研究 README、提交等。

## 使用
在 Actions 中选择 Collect public following activity，点击 Run workflow；首次提交工作流也会触发采集。检查 data/ten-day.json 和 data/daily.json 的 following_count、successful_count、errors。
工作流使用 GitHub 自动发放的仓库令牌，无需个人令牌。公开仓库会公开汇总后的关注者活动。若 Actions 权限不足，请检查仓库设置。

## 数据
- data/events.json：30 天滚动公开事件，按事件 ID 去重。
- data/daily.json：过去 24 小时候选（最多 25 个）。
- data/ten-day.json：过去 10 天候选（最多 25 个）。
- 每个项目含时间、关注者、事件类型及证据。评分用于压缩候选，不代表质量；Push 不一定是实质更新。
- API 可能延迟或截断历史；失败及疑似截断记录在输出中。不读取私有活动。
- GitHub 定时任务可能延迟，长期无活动的公开仓库可能自动禁用定时工作流。
- python -m unittest -v 运行模拟测试；python collect.py --user wanglu2016 --days 10 需要联网。
