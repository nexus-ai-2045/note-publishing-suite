"""鍵らしい値の検出: 題名URLの誤検出だけを外し、鍵は今までどおり止める。"""

from __future__ import annotations

import importlib.util
import random
import re
import time
import uuid
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
# 配布物の検査が試験の見本を鍵と見なさないよう、ほかの試験と同じく分けて書く。
KEY_PREFIX = "sk" + "-"
UUID = "3f2a9c1e-7b4d-4e8a-9c0b-1a2b3c4d5e6f"  # 架空の値
OLD = re.compile(KEY_PREFIX + r"[A-Za-z0-9_-]{20,}")


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    import sys

    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def patterns() -> list[re.Pattern[str]]:
    pre = [p for p in load("pre_publish_check").SECRET_PATTERNS if p.search(KEY_PREFIX + "A" * 30)]
    rules = load("provenance_leak_check").__dict__
    prov = [
        item["pattern"]
        for value in rules.values()
        if isinstance(value, list)
        for item in value
        if isinstance(item, dict) and item.get("id") == "openai_key"
    ]
    assert len(pre) == 1 and len(prov) == 1
    assert pre[0].pattern == prov[0], "2つの検査で規則がずれている"
    return [pre[0], re.compile(prov[0])]


KEYS = {
    "standalone_upper": KEY_PREFIX + "A" * 30,
    "standalone_lower": KEY_PREFIX + "abcdefghij" * 3,
    "standalone_slug_shape": KEY_PREFIX + "alpha-beta-gamma-delta-epsilon",
    "project_key": KEY_PREFIX + "proj-" + "aB3" * 12,
    "after_equals": "KEY=" + KEY_PREFIX + "a1" * 15,
    "after_quote": '"' + KEY_PREFIX + "a1" * 15 + '"',
    "after_japanese": "鍵は" + KEY_PREFIX + "a1" * 15,
    "after_underscore": "my_" + KEY_PREFIX + "a1" * 15,
    "after_slash": "https://example.com/" + KEY_PREFIX + "alpha-beta-gamma-delta-eps",
    "url_escaped": "key%3D" + KEY_PREFIX + "a1" * 15,
    "url_escaped_lower": "key%3d" + KEY_PREFIX + "a1" * 15,
    "escaped_newline": "\\n" + KEY_PREFIX + "a1" * 15,
    "glued_mixed_case": "token" + KEY_PREFIX + "aB3dE" * 6,
    "glued_long_run": "token" + KEY_PREFIX + "proj-" + "abc123" * 6,
    "escaped_newline_uuid": "\\n" + KEY_PREFIX + UUID,
    "escaped_newline_prefixed_uuid": "\\n" + KEY_PREFIX + "lf-" + UUID,
    "url_escaped_lower_uuid": "key%3d" + KEY_PREFIX + UUID,
    "glued_uuid": "token" + KEY_PREFIX + UUID,
    "slug_then_key": "https://example.com/musk-says-hello?k=" + KEY_PREFIX + "a1" * 15,
}


@pytest.mark.parametrize("text", KEYS.values(), ids=KEYS.keys())
def test_key_like_values_still_stop(text: str) -> None:
    assert OLD.search(text)
    assert all(pattern.search(text) for pattern in patterns())


@pytest.mark.parametrize(
    "text",
    [
        "https://example.com/2026/01/01/mu" + KEY_PREFIX + "says-neuralink-to-start-high-volume-production-by-2026",
        "https://example.com/mu" + KEY_PREFIX + "says-neuralink-to-start-039high-volume039-production-of-devices-by-2026",
        "[記事](https://example.com/ri" + KEY_PREFIX + "based-review-of-models-in-2026)",
        "https://example.com/ta" + KEY_PREFIX + "automation-with-small-models/",
    ],
)
def test_words_ending_in_sk_inside_url_slug_pass(text: str) -> None:
    assert OLD.search(text), "元の規則で止まっていた例だけを置く"
    assert not any(pattern.search(text) for pattern in patterns())


def test_random_uuid_after_escaped_newline_never_passes() -> None:
    rng = random.Random(20270101)
    pattern = patterns()[0]
    for _ in range(20000):
        value = str(uuid.UUID(int=rng.getrandbits(128), version=4))
        assert pattern.search("\\n" + KEY_PREFIX + value), value


def test_repeated_slug_shape_stays_fast() -> None:
    text = "ask-a-b-" * 20000
    started = time.perf_counter()
    for pattern in patterns():
        pattern.findall(text)
        pattern.search(text + "!")
    assert time.perf_counter() - started < 5
