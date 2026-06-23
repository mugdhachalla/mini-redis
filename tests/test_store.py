"""
Unit tests for MiniRedis core store.
Run with: python -m pytest tests/test_store.py -v
"""

import sys
import os
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from store import MiniRedis


def test_basic_set_get():
    s = MiniRedis()
    s.set("a", "1")
    assert s.get("a") == "1"
    assert s.get("missing") is None
    s.close()


def test_delete():
    s = MiniRedis()
    s.set("a", "1")
    assert s.delete("a") is True
    assert s.get("a") is None
    assert s.delete("a") is False
    s.close()


def test_ttl_expiry():
    s = MiniRedis()
    s.set("temp", "value", ttl=0.2)
    assert s.get("temp") == "value"
    time.sleep(0.3)
    assert s.get("temp") is None
    s.close()


def test_expire_command_on_existing_key():
    s = MiniRedis()
    s.set("a", "1")
    assert s.expire("a", 0.2) is True
    assert s.get("a") == "1"
    time.sleep(0.3)
    assert s.get("a") is None
    s.close()


def test_expire_on_missing_key_returns_false():
    s = MiniRedis()
    assert s.expire("nope", 5) is False
    s.close()


def test_ttl_reporting():
    s = MiniRedis()
    s.set("a", "1")  # no ttl
    assert s.ttl("a") == -1
    assert s.ttl("missing") == -2
    s.set("b", "2", ttl=10)
    remaining = s.ttl("b")
    assert 9 < remaining <= 10
    s.close()


def test_lru_eviction_order():
    s = MiniRedis(max_keys=3, sweep_interval=10)
    s.set("k1", "v1")
    s.set("k2", "v2")
    s.set("k3", "v3")
    s.get("k1")  # k1 now most-recently-used; k2 becomes least-recently-used
    s.set("k4", "v4")  # should evict k2
    assert s.exists("k1") is True
    assert s.exists("k2") is False
    assert s.exists("k3") is True
    assert s.exists("k4") is True
    s.close()


def test_stats_tracking():
    s = MiniRedis(max_keys=2, sweep_interval=10)
    s.set("a", "1")
    s.get("a")        # hit
    s.get("missing")  # miss
    s.set("b", "2")
    s.set("c", "3")   # evicts a
    stats = s.stats()
    assert stats["hits"] == 1
    assert stats["misses"] == 1
    assert stats["evictions"] == 1
    s.close()


def test_keys_excludes_expired():
    s = MiniRedis()
    s.set("a", "1")
    s.set("temp", "2", ttl=0.2)
    time.sleep(0.3)
    assert sorted(s.keys()) == ["a"]
    s.close()


if __name__ == "__main__":
    # Allow running without pytest installed
    test_fns = [v for k, v in list(globals().items()) if k.startswith("test_")]
    passed = 0
    for fn in test_fns:
        fn()
        passed += 1
        print(f"PASSED: {fn.__name__}")
    print(f"\n{passed}/{len(test_fns)} tests passed")
