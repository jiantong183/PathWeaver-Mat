# Dependencies

| Layer | Requirement | Status |
|---|---|---|
| Base offline pipeline | Python 3.10+ standard library | Required |
| Full Python tests / pypdf fallback | `pypdf==6.10.0`, `reportlab==4.4.9` | Required for all nine tests |
| MinerU parsing | `mineru[all]==3.4.4` in an isolated environment | Optional, large external install |
| Evidence viewer | Node.js >=22.13 and exact npm lockfile | Optional for pipeline; required for viewer build/tests |
| Sciverse retrieval | Authorized API token and network | Optional |

Install test extras with `python -m pip install -r requirements-test.txt`. MinerU is deliberately separated in `requirements-mineru.txt`. The package contains no Python virtual environment, npm modules, model weights, or container image.

The source run was observed on Python 3.12.13, pypdf 6.10.0, reportlab 4.4.9, MinerU 3.4.4, Windows 11, and Node.js 24.14.0. These observed versions do not override the minimum versions above.
