"""Frozen workload for PyYAML: load and dump the kinds of files people keep in YAML.

python yaml_work.py [n]   prints a sha256 of everything it loaded and dumped.
Mix: Kubernetes-style manifests (dumped, then loaded back), CI pipeline files written by hand
(comments, flow collections, block scalars, anchors, merge keys, quoted strings), and one large API description.
"""
import hashlib
import random
import sys

import yaml

N = int(sys.argv[1]) if len(sys.argv) > 1 else 650
r = random.Random(20261208)


def manifest(i):
    return {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {
            "name": f"svc-{i}",
            "labels": {"app": f"svc-{i}", "tier": r.choice(["web", "db", "cache"])},
            "annotations": {"note": "a longer description: with punctuation, and 'quotes'", "owner": "team-é" if i % 7 == 0 else "team-a"},
        },
        "spec": {
            "replicas": r.randint(1, 9),
            "paused": r.random() < 0.2,
            "template": {
                "spec": {
                    "containers": [
                        {
                            "name": f"c{j}",
                            "image": f"registry.example.com/team/app:{r.randint(1, 99)}.{j}",
                            "args": ["--port", str(8000 + j), "--verbose"],
                            "env": [{"name": f"VAR_{k}", "value": str(r.random())} for k in range(5)],
                            "resources": {"limits": {"cpu": "500m", "memory": "256Mi"}, "requests": {"cpu": 0.25, "memory": None}},
                        }
                        for j in range(3)
                    ]
                }
            },
        },
    }


CI = """\
# Pipeline @I@: build, test, publish
name: build-@I@
"on":
  push:
    branches: [main, "release/**", 'hotfix-@I@']
  pull_request: {types: [opened, synchronize], draft: false}
env: &defaults
  PYTHONUNBUFFERED: "1"
  RETRIES: @N@
  TIMEOUT: 12.5
  RATIO: 1e-3
  MASK: 0x1F
  BIG: 1_000_000
  DEBUG: false
  NOTE: ~
  SINCE: 2026-12-08
  TEXT: !!str 123
jobs:
  test:
    runs-on: ${{ matrix.os }}
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest]
        python: ["3.10", "3.11", "3.12"]   # quoted on purpose
    env:
      <<: *defaults
      STAGE: test
    steps:
      - uses: actions/checkout@v4
      - name: Install
        run: |
          python -m pip install -U pip
          pip install -e ".[test]"   # extras
          echo "job @I@: done"
      - name: Describe
        run: >
          this is a folded scalar that runs
          over several lines and ends here

          with a second paragraph
      - name: 'It''s a test'
        with: {path: "a\\tb\\u00e9", retries: @N@, flags: [--fast, --seed=@N@]}
      - name: plain scalar that is long enough
          to continue on a second line
        if: github.event_name == 'push' && contains(github.ref, 'refs/tags')
  publish:
    needs: [test]
    env: *defaults
    steps:
      - {name: upload, run: "twine upload dist/*"}
      - name: notify
        run: echo done
---
second: document
items:
- 1
- 2.5
- -3
- .inf
- null
- yes
"""


def api(n):
    paths = {}
    for i in range(n):
        paths[f"/v1/items/{i}"] = {
            "get": {
                "summary": f"Fetch item {i}",
                "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "integer", "minimum": 0}}],
                "responses": {"200": {"description": "OK"}, "404": {"description": "Not found: no such item"}},
            }
        }
    return {"openapi": "3.1.0", "info": {"title": "Items", "version": "1.0"}, "paths": paths}


h = hashlib.sha256()
objs = [manifest(i) for i in range(N)]
for o in objs:
    text = yaml.safe_dump(o)
    h.update(text.encode())
    back = yaml.safe_load(text)
    assert back == o
    h.update(repr(back).encode())
for i in range(N):
    text = CI.replace("@I@", str(i)).replace("@N@", str(r.randint(0, 9)))
    for doc in yaml.safe_load_all(text):
        h.update(repr(doc).encode())
big = api(N * 2)
text = yaml.safe_dump(big, sort_keys=False, default_flow_style=False, allow_unicode=True)
h.update(text.encode())
h.update(repr(yaml.safe_load(text)).encode())
print(h.hexdigest())
