# 赛事消息归档

本目录由 `tools/news_watch.py` 自动生成，**不要手工编辑**。

- 每周一 09:00（北京时间）由 GitHub Actions 自动跑一次，见 [配置说明](../docs/10-消息自动归档.md)
- 第一次抓到新增条目后，这里会出现 `YYYY-MM-DD.md` 和 `index.md`
- 目前已有**基线**（17 条，记录在 `state/news_state.json`），所以只有**新出现**的链接才会归档

## 手工跑一次

```bash
python tools/news_watch.py --dry-run   # 只看会抓到什么
python tools/news_watch.py             # 正式抓取
```

## 监控的站点

大赛官网（通知公告 / 首页 / 赛事动态）、江西教育网通知公告、九江学院机械学院、景德镇陶瓷大学团委。
要加源改 `tools/news_sources.json`，方法见 [docs/10](../docs/10-消息自动归档.md)。