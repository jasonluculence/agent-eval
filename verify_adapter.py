"""Perform a fresh CPU replay against both adapter endpoints."""
import json
from pathlib import Path
from fastapi.testclient import TestClient
from routing_adapter import app

if __name__ == "__main__":
    records=json.loads(Path("results/reliability.json").read_text())["records"]
    with TestClient(app) as client:
        for idx,row in enumerate(records):
            for endpoint,key in (("/nearest","choice"),("/guarded","route")):
                res=client.post(endpoint,json={"id":str(idx),"prompt":row["prompt"]})
                res.raise_for_status()
                assert res.json()==dict(id=str(idx),calls=[],answer=row[key])
    print("Reproduced",len(records)*2,"adapter responses")
