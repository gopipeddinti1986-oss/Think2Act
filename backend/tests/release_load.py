"""Loopback-only synthetic scenario for disposable PostgreSQL CI."""
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
from uuid import uuid4
import httpx

base = "http://127.0.0.1:8000/api/v1/"


def scenario(index):
    timings = []
    with httpx.Client(base_url=base, timeout=20) as client:
        def call(verb, url, data=None):
            start = perf_counter()
            response = client.request(verb,url,json=data)
            response.raise_for_status()
            timings.append(perf_counter()-start)
            return response.json()
        account = call("POST","auth/register",dict(email=f"{uuid4()}@example.org",name="Release check",password="TestAccount123!"))
        client.headers["Authorization"]="Bearer "+account["token"]["access_token"]
        goal=call("POST","goals",dict(title="Practice"))
        for j in range(8):
            task=call("POST","tasks",dict(goal_id=goal["id"],title=f"Prepare {index}-{j}",milestone=j==7))
        call("POST","tasks/"+task["id"]+"/complete")
        for _ in range(3):
            for path in ("goals","tasks","search?q=Prepare","career/summary","connections"):
                call("GET",path)
        assert len(call("GET","settings/export")["tasks"])==8
        call("DELETE","settings/account")
    return timings


if __name__=="__main__":
    with ThreadPoolExecutor(max_workers=4) as pool:
        timings=sorted(t for results in pool.map(scenario,range(8)) for t in results)
    p95=timings[int(len(timings)*.95)]
    print(f"{len(timings)} requests, 4 concurrent clients, p95 {p95:.3f}s")
    assert p95<5
