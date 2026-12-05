"""Network helpers (stdlib only, so they are unit-testable without the web stack)."""
import ipaddress


def normalize_ip(raw: str | None) -> str:
    """Bucket key for rate limiting.

    * IPv6 clients normally own a whole /64, so limiting single addresses is meaningless (one student could rotate
      through 2**64 addresses). IPv6 is therefore reduced to its /64 network.
    * IPv4-mapped IPv6 (::ffff:1.2.3.4) is reduced to the IPv4 address.
    * Anything unparseable is returned unchanged (never raises).
    """
    s = (raw or "").strip()
    if not s:
        return "unknown"
    try:
        ip = ipaddress.ip_address(s.split("%", 1)[0])  # drop an IPv6 zone id such as fe80::1%eth0
    except ValueError:
        return s
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped:
            return str(ip.ipv4_mapped)
        return str(ipaddress.ip_network(f"{ip}/64", strict=False))
    return str(ip)


def client_ip(peer: str | None, forwarded_for: str | None, hops: int) -> str:
    """Real client address. hops=0: the socket peer is used and X-Forwarded-For is ignored (it can be forged).
    hops=N: the N-th entry from the RIGHT is used, so only addresses appended by your own proxies are trusted."""
    peer = peer or "unknown"
    if hops <= 0:
        return normalize_ip(peer)
    parts = [p.strip() for p in (forwarded_for or "").split(",") if p.strip()]
    return normalize_ip(parts[-hops] if len(parts) >= hops else peer)
