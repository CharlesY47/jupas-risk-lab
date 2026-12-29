# JUPAS RiskLab 2026

> **用金融「因子模型 + 相关系数 + 肥尾蒙特卡洛」评估 HKDSE / JUPAS Band A 志愿爆雷风险。**

![License: MIT](https://img.shields.io/badge/License-MIT-0f5c5c.svg)
![Zero Dependencies](https://img.shields.io/badge/Stack-Vanilla%20HTML%2FJS-informational.svg)

大多数 JUPAS 算分器只回答「**单个**专业够不够分」，却忽略了真正让人落榜的头号杀手——**同板块扎堆带来的高相关性爆雷**（比如 Band A 三个志愿全是工程/CS，只要当年该板块整体涨分，就会一块穿仓）。

JUPAS RiskLab 把你的志愿当成一个**投资组合**：
- **433 个真实港校课程秒搜**：输入 JUPAS 编号（`JS4412`、`JS5240`、`JS4240`…）或中英文关键词模糊筛选，自动拉取公开往年 Median / LQ / UQ、弹性收生与面试标签。
- **因子分解 + 10,000 次蒙特卡洛模拟**：
  $$\Delta \text{Cutoff}_i = \sigma_i \cdot \left(\beta_i F_{\text{mkt}} + \gamma_i F_{\text{sector}(i)} + \sqrt{1-\beta_i^2-\gamma_i^2}\,\varepsilon_i\right)$$
  同时对比 **真实相关全炸概率** vs **天真以为各自独立的误判值**，支持切换 **肥尾 `Student-t(df=4)`** 与 **正态分布** 及 5 种极端压力测试。
- **基本面「财报标签」**：附 22 所香港高校公开 `2024/25 UGC GES` 校级平均月薪、就业/升学率、QS 排名，以及 `MOAT`（牌照/硬壁垒）、`OPTION`（大类收生期权）、`VOL`（相对波动率）。
- **低相关稳健备选推荐**：自动从 433 个课程中筛选不同板块 + 精确公式够稳的保底方案，**一键替换 A3** 直观对比风控效果。
- **DeepSeek 投研诊断（可选）**：
  - 本地运行 `server.py` 时走 `/api/ai/analyze` 代理（支持环境变量 / `.env` 配置 `DEEPSEEK_API_KEY`）。
  - 部署在 GitHub Pages / Cloudflare Pages 等纯静态环境时，自动切换为浏览器端由**访客填入自己的 Key 直连 DeepSeek**，仓库**绝不包含任何密钥**。

---

## 本地运行

```bash
python server.py
# 打开 http://127.0.0.1:8788
```

或者直接用浏览器打开 `index.html`（除 DeepSeek 代理外所有算分与模拟均 100% 离线可用）。

## 部署到 GitHub Pages / Cloudflare Pages

本仓库根目录就是纯静态站点（`index.html` + `jupas_data.js`）：
- **GitHub Pages**：Settings → Pages → Source 选 `Deploy from a branch` → 分支 `main` / `/ (root)`，保存即可获得 `https://<你的用户名>.github.io/<仓库名>/`。
- **Cloudflare Pages**：直接拖拽上传或关联仓库，Build command 留空，Output directory 填 `/`。

> **安全提醒**：切勿将 `.env` 或个人 DeepSeek API Key 提交到仓库。

---

## 数据来源与诚实声明

- 433 个课程及 22 所院校公开参考统计数据来自 [lumina-ai-edu/hkdse-jupas-open-data](https://github.com/lumina-ai-edu/hkdse-jupas-open-data)（**MIT License**）。
- 交互流程灵感致谢 [JUPASCal/JUPASCal.github.io](https://github.com/JUPASCal/JUPASCal.github.io)；本项目 UI 代码与配色、蒙特卡洛风险模型均为独立原生实现。
- `GES` 起薪与就业率为**院校级公开平均值**，不等同于单一专业起薪。
- 公开简表未展开校内隐藏权重的部分院校课程（如部分 CityU / HKUST / PolyU 课程）在界面中明确标为 **`~估算`**，可点击分值直接修改为大学官方计分器精确值。
- 本工具仅作升学风险分析参考，非官方机构，不构成任何录取保证。

## License

MIT — 见 [LICENSE](./LICENSE)。
