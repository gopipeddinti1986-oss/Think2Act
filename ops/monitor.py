"""Run every minute on the release host with the same Compose environment."""
import json
import os
import subprocess
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlsplit


def unhealthy():
    compose = Path(__file__).with_name("compose.release.yml")
    raw = subprocess.check_output(["docker","compose","-f",str(compose),"ps","--format","json"], text=True)
    rows = json.loads(raw) if raw.strip().startswith("[") else [json.loads(line) for line in raw.splitlines()]
    services = {r["Service"]:r for r in rows}
    missing = [name for name in ("api","worker","backup") if services.get(name,{}).get("Health")!="healthy"]
    try:
        with urlopen("https://"+os.environ["DOMAIN"]+"/health/ready",timeout=5) as response:
            if json.load(response).get("status")!="ready":
                missing.append("readiness")
    except Exception:
        missing.append("https")
    return missing


if __name__ == "__main__":
    try:
        issues = unhealthy()
    except Exception:
        issues = ["monitor"]
    if issues:
        message = "Think2Act "+os.environ["STAGE"]+" unhealthy: "+", ".join(issues)
        hook = os.getenv("ALERT_WEBHOOK","")
        if urlsplit(hook).scheme == "https":
            req = Request(hook, data=json.dumps({"text":message}).encode(),headers={"Content-Type":"application/json"})
            with urlopen(req, timeout=8) as response:
                response.read(1024)
        raise SystemExit(message)
