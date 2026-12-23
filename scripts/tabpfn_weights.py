"""Download the TabPFN v2 weights to where the forecasters read them, and keep the file only if its hash is the frozen one."""
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = "https://huggingface.co/Prior-Labs/TabPFN-v2-reg/resolve/main/tabpfn-v2-regressor.ckpt"
PATH = Path.home() / ".cache" / "tabpfn" / "tabpfn-v2-regressor.ckpt"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    want = json.loads((ROOT / "data" / "backtests" / "props_tabpfn_T-props-1_frozen.json").read_text())["weights_sha256"]
    if PATH.exists() and sha(PATH) == want:
        return 0
    PATH.parent.mkdir(parents=True, exist_ok=True)
    part = PATH.with_suffix(".part")
    urllib.request.urlretrieve(URL, part)
    if sha(part) != want:
        part.unlink()
        print("::error::the downloaded TabPFN weights do not match the frozen hash; not kept")
        return 1
    part.replace(PATH)
    print("TabPFN weights downloaded and checked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
