"""Lightweight zero-dependency server for JUPAS RiskLab (port 8788) with DeepSeek API proxy."""

from __future__ import annotations

import json
import mimetypes
import os
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PORT = int(os.environ.get("JUPAS_LAB_PORT", "8788"))
HOST = os.environ.get("JUPAS_LAB_HOST", "127.0.0.1")
DS_ENDPOINT = "https://api.deepseek.com/chat/completions"

mimetypes.add_type("application/javascript; charset=utf-8", ".js")
mimetypes.add_type("text/html; charset=utf-8", ".html")


def _load_env_key() -> str:
    val = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if val:
        return val
    env_file = ROOT / ".env"
    if env_file.is_file():
        try:
            for line in env_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                if k.strip() == "DEEPSEEK_API_KEY":
                    return v.strip().strip('"').strip("'")
        except OSError:
            pass
    return ""


def _send_json(handler: SimpleHTTPRequestHandler, status: int, obj: dict) -> None:
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def _build_prompt(payload: dict) -> tuple[str, str]:
    system_prompt = (
        "你是一位精通香港 HKDSE / JUPAS 招生规则与量化投资组合风控的投研分析师。"
        "请用简洁、犀利、有数据支撑的中文（不讲空话套话），像写投行研报一样诊断用户的 Band A 志愿组合。\n"
        "请严格按以下 4 个小节输出 Markdown：\n"
        "### 1. 一句话评级（超配 / 标配 / 高危同质化减配）\n"
        "### 2. 相关性爆雷诊断\n"
        "分析同板块扎堆风险、真实全炸概率 vs 天真独立误判的差距，以及排位是否倒挂。\n"
        "### 3. 基本面体检（护城河 / 校级起薪 / 大类期权 / 流动性风险）\n"
        "明确区分「院校级 24/25 GES 平均起薪」和具体专业差异；指出硬牌照壁垒（MOAT）、大类收生期权（OPTION）与 ~估算 分数需要去官网核对的地方。\n"
        "### 4. 具体调仓建议\n"
        "结合用户偏好与提供的低相关稳健候选，给出 1–2 个可执行替换方案（附 JS 编号与风险下降逻辑）。\n"
        "总字数控制在 550–800 字内，直接给干货。"
    )

    grades = payload.get("grades", {})
    raw_best = payload.get("rawBest", "")
    choices = payload.get("choices", [])
    metrics = payload.get("metrics", {})
    hedges = payload.get("hedges", [])
    note = str(payload.get("userNote") or "").strip()

    user_parts = [
        f"【DSE 成绩】{json.dumps(grades, ensure_ascii=False)}（{raw_best}）",
        f"【组合量化指标】全炸概率(真实相关)={metrics.get('wipeoutPct')}%, 天真独立误判={metrics.get('naivePct')}%, 平均两两相关性={metrics.get('avgRho')}, 分布={metrics.get('distMode')}",
        "【当前 Band A 志愿】",
    ]
    for c in choices:
        user_parts.append(
            f"- {c.get('slot')} {c.get('code')} {c.get('uni')} {c.get('zh')} | 板块={c.get('sector')} | "
            f"我的分={c.get('myScore')}({'精确' if c.get('exact') else '估算'}) | "
            f"Med={c.get('med')} LQ={c.get('lq')} UQ={c.get('uq')} | 单科命中率={c.get('hitPct')}% | "
            f"标签={','.join(c.get('tags') or [])} | 校级GES={c.get('uniGes')}"
        )
    if hedges:
        user_parts.append("【系统筛出的低相关稳健候选】")
        for h in hedges[:6]:
            user_parts.append(
                f"- {h.get('code')} {h.get('uni')} {h.get('zh')} | 板块={h.get('sector')} | 我的分={h.get('myScore')} vs Med={h.get('med')} (+{h.get('z')}σ) | 校级GES={h.get('uniGes')}"
            )
    if note:
        user_parts.append(f"【用户补充偏好】{note}")

    return system_prompt, "\n".join(user_parts)


class LabHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        route = self.path.split("?", 1)[0]
        if route == "/api/health":
            return _send_json(self, 200, {"ok": True, "service": "jupas-lab", "port": PORT})
        if route == "/api/ai/status":
            return _send_json(self, 200, {
                "ok": True,
                "has_env_key": bool(_load_env_key()),
                "models": ["deepseek-chat", "deepseek-reasoner"],
                "endpoint": DS_ENDPOINT,
            })
        parts = [seg for seg in route.split("/") if seg]
        if any(seg.startswith(".") for seg in parts) or route.lower().endswith(".py"):
            return _send_json(self, 403, {"ok": False, "error": "禁止访问受保护文件"})
        if self.path in ("/", ""):
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self):
        route = self.path.split("?", 1)[0]
        if route != "/api/ai/analyze":
            return _send_json(self, 404, {"ok": False, "error": "未知接口"})

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > 65536:
            return _send_json(self, 400, {"ok": False, "error": "请求体大小无效"})

        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            return _send_json(self, 400, {"ok": False, "error": "JSON 解析失败"})
        if not isinstance(payload, dict):
            return _send_json(self, 400, {"ok": False, "error": "请求体必须为 JSON 对象"})

        choices_in = payload.get("choices", [])
        if not isinstance(choices_in, list) or not all(
            isinstance(c, dict)
            and (c.get("tags") is None or (isinstance(c.get("tags"), list) and all(isinstance(t, str) for t in c.get("tags"))))
            for c in choices_in
        ):
            return _send_json(self, 400, {"ok": False, "error": "choices 必须为对象数组（tags 若提供须为字符串数组）"})
        hedges_in = payload.get("hedges", [])
        if not isinstance(hedges_in, list) or not all(isinstance(h, dict) for h in hedges_in):
            return _send_json(self, 400, {"ok": False, "error": "hedges 必须为对象数组"})
        grades_in = payload.get("grades", {})
        if grades_in is not None and not isinstance(grades_in, dict):
            return _send_json(self, 400, {"ok": False, "error": "grades 必须为 JSON 对象"})
        metrics_in = payload.get("metrics", {})
        if metrics_in is not None and not isinstance(metrics_in, dict):
            return _send_json(self, 400, {"ok": False, "error": "metrics 必须为 JSON 对象"})

        user_key = str(payload.get("apiKey") or "").strip()
        api_key = user_key or _load_env_key()
        if not api_key:
            return _send_json(self, 400, {
                "ok": False,
                "error": "未提供 DeepSeek API Key。请在输入框填入你的 Key，或在服务器设置 DEEPSEEK_API_KEY 环境变量 / .env 文件。",
            })

        model = str(payload.get("model") or "deepseek-chat").strip()
        if model not in ("deepseek-chat", "deepseek-reasoner"):
            model = "deepseek-chat"

        sys_prompt, usr_prompt = _build_prompt(payload)
        req_body = {
            "model": model,
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": usr_prompt},
            ],
            "stream": False,
        }
        if model == "deepseek-chat":
            req_body["temperature"] = 0.5
            req_body["max_tokens"] = 1400
        else:
            req_body["max_tokens"] = 3000

        req = urllib.request.Request(
            DS_ENDPOINT,
            data=json.dumps(req_body, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                err_json = json.loads(e.read().decode("utf-8"))
                detail = str((err_json.get("error") or {}).get("message") or "")
            except Exception:
                pass
            return _send_json(self, 502, {
                "ok": False,
                "error": f"DeepSeek API 返回 HTTP {e.code}" + (f"：{detail}" if detail else ""),
            })
        except Exception as e:
            return _send_json(self, 502, {"ok": False, "error": f"连接 DeepSeek 失败：{e}"})

        choices = data.get("choices") or []
        msg = (choices[0].get("message") if choices else None) or {}
        content = str(msg.get("content") or "").strip()
        reasoning = str(msg.get("reasoning_content") or "").strip()
        usage = data.get("usage") or {}
        return _send_json(self, 200, {
            "ok": True,
            "model": data.get("model") or model,
            "content": content,
            "reasoning": reasoning,
            "usage": {
                "prompt_tokens": usage.get("prompt_tokens"),
                "completion_tokens": usage.get("completion_tokens"),
                "total_tokens": usage.get("total_tokens"),
            },
        })

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    srv = ThreadingHTTPServer((HOST, PORT), LabHandler)
    print(f"JUPAS RiskLab serving {ROOT} on http://{HOST}:{PORT}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
