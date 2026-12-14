"""Independent, user-requested single responses without tools or session history."""
from __future__ import annotations

import json
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from freehand import session
from freehand.runtime.agent import Agent
from freehand.runtime.compaction import SummaryRequest


def answer(config: dict, question: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="freehand-compare-") as directory:
        root = Path(directory)
        config.update(workdir=directory, progress_updates=False, status_line=False, request_extra={},
                      stream_idle_timeout_ms=90000,
                      max_output_tokens=min(config.get("max_output_tokens") or 4096, 4096))
        (root / "config.json").write_text(json.dumps(config), encoding="utf-8")
        (root / "prompt.md").write_text("", encoding="utf-8")
        agent = Agent(root)
        agent.log_to_stderr = False
        timer = threading.Timer(120, agent.cancel)
        timer.daemon = True
        timer.start()
        try:
            agent.start()
            request = SummaryRequest(agent)
            request.prompt = ""
            request.items = [agent.provider.user([{"type": "input_text", "text": question}])]
            agent._summary_request = request
            response = agent._send_once(*agent.credentials())
            agent.account(response)
            _, calls, result = agent.provider.digest(response, False)
            meta = agent.meta
            return {"text": result if not calls else "", "status": response.get("status"),
                    "tokens": meta["input_tokens"] + meta["output_tokens"],
                    "cost": meta["cost_usd"] if meta.get("cost_known", True) else None}
        except Exception:
            return {"status": "failed", "text": ""}
        finally:
            timer.cancel()
            if hasattr(getattr(agent, "provider", None), "close"):
                agent.provider.close()


def compare(data: dict, cwd: Path) -> dict:
    from freehand import ui
    models, question = data.get("models"), data.get("question")
    if (not isinstance(models, list) or len(models) != 2
            or not all(isinstance(model, str) and model.strip() and len(model) <= 256 for model in models)
            or models[0].strip() == models[1].strip()):
        raise ValueError("Choose two different models.")
    if not isinstance(question, str) or not question.strip() or len(question) > 32000:
        raise ValueError("Enter a question up to 32,000 characters.")
    if data.get("scope") != ui.models_scope(session.new_config(cwd, interactive=True)):
        raise ValueError("Connection changed. Reopen the comparison.")
    configs = [session.new_config(cwd, interactive=False, overrides={"model": model.strip()}) for model in models]
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(answer, config, question) for config in configs]
        return {"answers": [future.result() for future in futures]}
