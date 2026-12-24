#!/usr/bin/env python3
"""Vertex AI Express 新模型真实 Location 一键探测脚本（不入生产镜像）。

用法:
    python scripts/probe_model_locations.py <MODEL_NAME> <EXPRESS_KEY> <PROJECT_ID> [--verify-gen]
"""

import concurrent.futures
import json
import sys
import urllib.error
import urllib.request

ENDPOINTS = [
    ("global", "aiplatform.googleapis.com"),
    ("us", "aiplatform.us.rep.googleapis.com"),
    ("eu", "aiplatform.eu.rep.googleapis.com"),
] + [
    (r, f"{r}-aiplatform.googleapis.com")
    for r in [
        "us-central1", "us-east1", "us-east4", "us-east5", "us-south1", "us-west1", "us-west4",
        "europe-west1", "europe-west2", "europe-west3", "europe-west4", "europe-west6",
        "europe-west8", "europe-west9", "europe-north1", "europe-central2", "europe-southwest1",
        "asia-east1", "asia-east2", "asia-northeast1", "asia-northeast2", "asia-northeast3",
        "asia-southeast1", "asia-south1", "australia-southeast1",
        "northamerica-northeast1", "southamerica-east1", "me-central1", "me-west1",
    ]
]


def _post_json(url: str, payload: bytes, timeout: int = 10):
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception as e:
        return f"ERR:{type(e).__name__}"


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--verify-gen"]
    verify_gen = "--verify-gen" in sys.argv[1:]
    if len(args) < 3:
        print(
            "Usage: python scripts/probe_model_locations.py <MODEL_NAME> <EXPRESS_KEY> <PROJECT_ID> [--verify-gen]",
            file=sys.stderr,
        )
        return 2

    model, api_key, proj = args[0], args[1], args[2]
    count_body = b'{"contents":[{"role":"user","parts":[{"text":"hi"}]}]}'
    gen_body = json.dumps(
        {
            "contents": [{"role": "user", "parts": [{"text": "hi"}]}],
            "generationConfig": {"maxOutputTokens": 8},
        }
    ).encode("utf-8")

    def probe_count(item):
        loc, host = item
        url = (
            f"https://{host}/v1beta1/projects/{proj}/locations/{loc}"
            f"/publishers/google/models/{model}:countTokens?key={api_key}"
        )
        return loc, host, _post_json(url, count_body, timeout=10)

    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
        results = list(ex.map(probe_count, ENDPOINTS))

    ok = [(loc, host) for loc, host, code in results if code == 200]
    print(f"Model: {model} | countTokens Available ({len(ok)}):")
    for loc, host in ok:
        if verify_gen:
            gen_url = (
                f"https://{host}/v1beta1/projects/{proj}/locations/{loc}"
                f"/publishers/google/models/{model}:generateContent?key={api_key}"
            )
            gen_status = _post_json(gen_url, gen_body, timeout=20)
            print(f"  - {loc:24s} -> https://{host}/ | generateContent={gen_status}")
        else:
            print(f"  - {loc:24s} -> https://{host}/")

    if ok:
        print("\nexpress_locations JSON:")
        print(json.dumps([loc for loc, _ in ok], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
