"""Pure-logic tests for the v1.2 fixes (stdlib only: no web stack needed)."""
import json
import threading
from datetime import datetime, timedelta

import pytest

from app import campus_config
from app.config import ConfigError, load_settings
from app.netutil import client_ip, normalize_ip
from app.privacy import redact
from app.ratelimit import RateLimiter

T0 = datetime(2026, 3, 2, 12, 0)


def test_ipv6_clients_share_one_bucket_per_64():
    a, b = "2001:db8:1:2:aaaa:bbbb:cccc:dddd", "2001:db8:1:2:1:2:3:4"
    assert normalize_ip(a) == normalize_ip(b) == "2001:db8:1:2::/64"
    assert normalize_ip("2001:db8:1:3::1") != normalize_ip(a)


def test_ip_normalisation_edge_cases():
    assert normalize_ip("::ffff:1.2.3.4") == "1.2.3.4"
    assert normalize_ip("fe80::1%eth0") == "fe80::/64"
    assert normalize_ip("") == "unknown" and normalize_ip(None) == "unknown"
    assert normalize_ip("not-an-ip") == "not-an-ip"  # never raises


def test_forwarded_for_trust_rules():
    assert client_ip("10.0.0.1", "6.6.6.6, 5.6.7.8", 1) == "5.6.7.8"      # one proxy of ours: rightmost entry
    assert client_ip("10.0.0.1", "5.6.7.8, 10.9.9.9", 2) == "5.6.7.8"     # two proxies
    assert client_ip("10.0.0.1", "6.6.6.6", 0) == "10.0.0.1"              # hops=0: header ignored (forgeable)
    assert client_ip("10.0.0.1", "", 2) == "10.0.0.1"                      # fewer entries than hops: fall back to the peer


def test_rate_limiter_survives_concurrent_use():
    rl, errors = RateLimiter(), []

    def worker(i):
        try:
            for j in range(2000):
                rl.check(f"k{i}-{j % 300}", 5, 60, T0 + timedelta(seconds=j))  # forces many sweeps while others iterate
                rl.blocked(f"k{i}-{j % 300}", 5, 60, T0)
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors


def test_rate_limiter_keeps_long_window_keys():
    rl = RateLimiter()
    for _ in range(3):
        rl.check("slow", 3, 7200, T0)  # 2 h window is longer than the 1 h idle sweep
    for i in range(600):
        rl.check(f"x{i}", 5, 60, T0 + timedelta(minutes=90))  # triggers a sweep 90 min later
    assert rl.blocked("slow", 3, 7200, T0 + timedelta(minutes=90))[0] is True


def test_redaction_hardening():
    assert "[email removed]" in redact("mail me at te\u200bst@uni.example")        # zero-width space inside the address
    assert "[handle removed]" in redact("dm @student_99 about it") and "student_99" not in redact("dm @student_99")
    assert "\u202e" not in redact("normal \u202etext")                               # bidi override stripped
    assert "[phone removed]" in redact("call \uff15\uff15\uff15\uff11\uff12\uff13\uff14\uff15\uff16\uff17")  # full-width digits
    assert "\u2011" not in redact("Wi\u2011Fi down")                                  # NFKC folds the non-breaking hyphen


@pytest.mark.parametrize("bad", ["NaN", "Infinity", "-Infinity"])
def test_campus_file_rejects_non_finite_numbers(bad):
    raw = json.loads('{"name":"U","buildings":[{"code":"A","name":"A","x":%s,"y":0,"w":10,"h":10}]}' % bad)
    with pytest.raises(campus_config.CampusConfigError):
        campus_config.parse(raw)


def test_campus_file_requires_real_boolean_for_fictional():
    ok = {"name": "U", "buildings": [{"code": "A", "name": "A", "x": 0, "y": 0, "w": 10, "h": 10}]}
    assert campus_config.parse({**ok, "fictional": False}).fictional is False
    with pytest.raises(campus_config.CampusConfigError):
        campus_config.parse({**ok, "fictional": "false"})  # bool("false") would have been True


def test_maintenance_interval_setting():
    assert load_settings({}).maintenance_interval_min == 30
    assert load_settings({"MAINTENANCE_INTERVAL_MIN": "0"}).maintenance_interval_min == 0
    for bad in ("abc", "-1", "5000"):
        with pytest.raises(ConfigError):
            load_settings({"MAINTENANCE_INTERVAL_MIN": bad})
