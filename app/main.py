import csv
import io
import os
from collections import defaultdict

import boto3
from fastapi import FastAPI, HTTPException

BUCKET = os.environ["PROCESSED_BUCKET"]
s3 = boto3.client("s3")
app = FastAPI(title="Athlete Stats API")


def load_rows():
    """Read every cleaned results file from the processed bucket."""
    rows = []
    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=BUCKET, Prefix="results/"):
        for obj in page.get("Contents", []):
            body = s3.get_object(Bucket=BUCKET, Key=obj["Key"])["Body"].read().decode("utf-8")
            for athlete_id, test_date, test_name, value in csv.reader(io.StringIO(body)):
                rows.append({"athlete_id": athlete_id, "test_date": test_date,
                             "test_name": test_name, "value": float(value)})
    return rows


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/athletes")
def athletes():
    return sorted({r["athlete_id"] for r in load_rows()})


@app.get("/athletes/{athlete_id}/improvement")
def improvement(athlete_id: str):
    by_test = defaultdict(list)
    for r in load_rows():
        if r["athlete_id"] == athlete_id:
            by_test[r["test_name"]].append((r["test_date"], r["value"]))
    if not by_test:
        raise HTTPException(status_code=404, detail="Athlete not found")

    summary = {}
    for test, results in by_test.items():
        results.sort()
        first, latest = results[0][1], results[-1][1]
        summary[test] = {"first": first, "latest": latest,
                         "change": round(latest - first, 3), "tests": len(results)}
    return {"athlete_id": athlete_id, "tests": summary}
