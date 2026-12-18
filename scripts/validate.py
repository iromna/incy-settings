import base64
import ipaddress
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
PROFILES = {"ru-split": "true", "global": "true", "ru-blocked-only": "false"}
BACKUPS = {"desktop": "windows", "mobile": "ios"}
RAW = "https://raw.githubusercontent.com/iromna/incy-settings/main/routing/json/"
GEO = "https://raw.githubusercontent.com/runetfreedom/russia-v2ray-rules-dat/release/"
DNS = {
    "Remote": ("https://cloudflare-dns.com/dns-query", "1.1.1.1"),
    "Domestic": ("https://common.dot.dns.yandex.net/dns-query", "77.88.8.8"),
}
LOCAL = tuple(map(ipaddress.ip_network, (
    "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16", "172.16.0.0/12",
    "192.168.0.0/16", "224.0.0.0/4", "255.255.255.255/32", "::1/128", "fc00::/7",
    "fe80::/10", "ff00::/8",
)))
PRIVATE_FIELDS = ("password", "username", "token", "subscriptionurl", "privatekey", "uuid",
                  "hwid", "deviceid", "authorization", "secret")
PRIVATE_DATA = re.compile(
    r"(?i)\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b|"
    r"[\w.+-]+@[\w.-]+\.\w+|[a-z]:[\\/]users[\\/]|/(?:home|Users)/"
)
PUBLIC_URLS = {url for url, _ in DNS.values()} | {
    GEO + "geoip.dat", GEO + "geosite.dat",
    "https://cp.cloudflare.com", "https://cp.cloudflare.com/generate_204",
}
SECTION = re.compile(r"^## (.+)\n\n```text\n(incy://\S+)\n```$", re.MULTILINE)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def invalid_number(value):
    raise ValueError(f"Invalid JSON number: {value}")


def check_private(value, location):
    if isinstance(value, dict):
        for key, entry in value.items():
            field = re.sub(r"[^a-z0-9]", "", key.lower())
            if field.endswith(PRIVATE_FIELDS) and not (key == "send_hwid" and isinstance(entry, bool)):
                require(not entry, f"{location}: private field {key}")
            check_private(key, location)
            check_private(entry, location)
    elif isinstance(value, list):
        for entry in value:
            check_private(entry, location)
    elif isinstance(value, str):
        require(not PRIVATE_DATA.search(value), f"{location}: possible personal data")
        require("://" not in value or value in PUBLIC_URLS, f"{location}: unexpected URL")


def read_json(path):
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys,
                      parse_constant=invalid_number)
    require(isinstance(data, dict), f"{path.name}: expected an object")
    check_private(data, path.name)
    return data


def check_fields(data, expected, location):
    require(isinstance(data, dict), f"{location}: expected an object")
    for key, value in expected.items():
        require(key in data and type(data[key]) is type(value) and data[key] == value,
                f"{location}: unexpected or missing {key}")


def check_rules(profile, name):
    for suffix in ("Sites", "Ip"):
        seen = set()
        for side in ("Direct", "Proxy", "Block"):
            field = side + suffix
            rules = profile[field]
            require(isinstance(rules, list), f"{name}: invalid {field}")
            for rule in rules:
                require(isinstance(rule, str) and rule and rule == rule.strip(),
                        f"{name}: invalid {field} entry")
                require(rule not in seen, f"{name}: duplicate or conflicting {field} rule")
                seen.add(rule)
                if suffix == "Sites":
                    require(re.fullmatch(r"geosite:[a-z0-9][a-z0-9-]*|domain:[a-z0-9-]+(?:\.[a-z0-9-]+)+", rule),
                            f"{name}: invalid domain rule")
                elif not re.fullmatch(r"geoip:[a-z0-9][a-z0-9-]*", rule):
                    net = ipaddress.ip_network(rule)
                    if side != "Direct":
                        require(not any(net.overlaps(local) for local in LOCAL),
                                f"{name}: {field} overrides a local network")
    require("geosite:private" in profile["DirectSites"] and "geoip:private" in profile["DirectIp"],
            f"{name}: missing local routes")
    if name == "global":
        local_ips = {"geoip:private", "224.0.0.0/24", "255.255.255.255/32", "ff02::/16"}
        require(profile["DirectSites"] == ["geosite:private"] and set(profile["DirectIp"]) == local_ips,
                f"{name}: unexpected direct routes")
    else:
        proxy = {"geosite:ru-blocked", "geosite:discord", "geosite:roblox", "domain:rutracker.org"}
        require(proxy.issubset(profile["ProxySites"]) and "geoip:ru-blocked" in profile["ProxyIp"],
                f"{name}: missing proxy routes")
        require("geosite:category-public-tracker" in profile["DirectSites"], f"{name}: missing trackers")
    if name == "ru-split":
        require("geosite:category-ru" in profile["DirectSites"] and "geoip:ru" in profile["DirectIp"],
                f"{name}: missing Russian routes")


def load_profiles():
    profiles = {}
    for name, default in PROFILES.items():
        p = read_json(ROOT / "routing/json" / f"{name}.json")
        require(isinstance(p["Name"], str) and p["Name"].strip() == p["Name"] and p["Name"]
                and p["Name"].isprintable(),
                f"{name}: invalid profile name")
        require(isinstance(p["LastUpdated"], str) and re.fullmatch(r"[1-9][0-9]{9}", p["LastUpdated"]),
                f"{name}: LastUpdated must be a Unix timestamp in seconds")
        check_fields(p, {
            "GlobalProxy": default, "RouteOrder": "block-proxy-direct", "DomainStrategy": "IPIfNonMatch",
            "FakeDNS": "false", "UseChunkFiles": "false", "BlockSites": [], "BlockIp": [],
            "Geoipurl": GEO + "geoip.dat", "Geositeurl": GEO + "geosite.dat",
            "DnsHosts": {urlsplit(url).hostname: ip for url, ip in DNS.values()},
        }, name)
        for side, (url, ip) in DNS.items():
            check_fields(p, {side + "DNSType": "DoH", side + "DNSDomain": url, side + "DNSIP": ip}, name)
        check_rules(p, name)
        profiles[name] = p
    require(len({p["Name"] for p in profiles.values()}) == len(profiles), "Duplicate profile names")
    return profiles


def check_backup(path, platform):
    backup = read_json(path)
    base = {
        "version": 1, "platform": platform, "subscriptions": [], "manualConfigs": [],
        "routingProfiles": [], "selectedProfileId": None, "favorites": [],
    }
    keys = set(base) | {"appVersion", "createdAt", "settings"}
    if platform == "windows":
        keys.add("platformExtras")
    require(set(backup) == keys, f"{path.name}: unexpected or missing backup fields")
    check_fields(backup, base, path.name)
    require(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", backup["appVersion"]), f"{path.name}: invalid version")
    datetime.strptime(backup["createdAt"], "%Y-%m-%dT%H:%M:%SZ")
    settings = backup["settings"]
    check_fields(settings, {
        "allow_lan_connections": True, "allow_lan_hotspot": False, "allow_lan_via_proxy": False,
        "routing_profiles_enabled": True, "send_hwid": True, "update_on_launch": True,
        "vpn_dns": "198.18.0.2", "ping_timeout": 15,
        "use_fragmentation": False, "use_mux": False, "use_noises": False,
    }, path.name)
    if platform == "windows":
        check_fields(backup["platformExtras"], {
            "per_app_proxy_apps": [], "per_app_proxy_match_modes": {}, "ui_scale": 140,
        }, path.name)
        check_fields(settings, {
            "tunnel_mode": "TUN", "per_app_proxy_enabled": False, "kill_switch": False,
            "tcp_max_connections": 512, "udp_max_connections": 256,
            "auto_update_enabled": True, "auto_update_interval": 720,
            "remote_dns": DNS["Remote"][0], "domestic_dns": DNS["Domestic"][0], "enable_fake_dns": False,
        }, path.name)
        routes = settings["excluded_routes"]
        require(isinstance(routes, str) and set(map(ipaddress.ip_network, routes.splitlines())) == set(LOCAL),
                f"{path.name}: unexpected TUN exclusions")
    else:
        check_fields(settings, {"auto_update_interval": "12h", "no_limit_mode": True, "proxy_apns": False},
                     path.name)
    return backup["appVersion"]


def compact(profile):
    return json.dumps(profile, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def sections(path):
    source = path.read_text(encoding="utf-8")
    matches = list(SECTION.finditer(source))
    require(len(matches) == source.count("incy://") == len(PROFILES),
            f"{path.name}: expected {len(PROFILES)} profile links")
    return source, matches


def check_links(profiles):
    for file in ("one-time.md", "autoupdate.md"):
        _, matches = sections(ROOT / "routing" / file)
        for (name, profile), match in zip(profiles.items(), matches):
            heading, link = match.groups()
            require(heading == profile["Name"], f"{file}: wrong heading for {name}")
            if file == "one-time.md":
                prefix = "incy://routing/onadd/"
                require(link.startswith(prefix) and base64.b64decode(link[len(prefix):], validate=True)
                        == compact(profile), f"{file}: stale import for {name}")
            else:
                require(link == f"incy://autorouting/onadd/{RAW}{name}.json", f"{file}: wrong URL for {name}")


def slug(title):
    return re.sub(r"[^\w\s-]", "", title.lower()).replace(" ", "-")


def check_markdown(profiles, versions):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for name, profile in profiles.items():
        title = profile["Name"]
        rows = [line for line in readme.splitlines() if f"[{title}](routing/json/{name}.json)" in line]
        require(len(rows) == 1 and all(f"(routing/{method}.md#{slug(title)})" in rows[0]
                                       for method in ("autoupdate", "one-time")),
                f"README.md: wrong installation links for {name}")
    for name, version in versions.items():
        require(any(f"(backup/{name}.json)" in line and version in line for line in readme.splitlines()),
                f"README.md: check {name} link and version")
    for path in (ROOT / "README.md", *sorted((ROOT / "routing").glob("*.md"))):
        for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            if urlsplit(link).scheme:
                continue
            target, _, anchor = link.partition("#")
            dest = (path.parent / target).resolve() if target else path
            require(dest.is_file() and ROOT in dest.parents, f"{path.name}: broken link {link}")
            if anchor and dest.suffix == ".md":
                headings = re.findall(r"(?m)^#{1,6} (.+)$", dest.read_text(encoding="utf-8"))
                require(anchor in map(slug, headings), f"{path.name}: broken anchor {link}")


def main():
    for folder, expected in (("routing", {f"json/{n}.json" for n in PROFILES}),
                             ("backup", {f"{n}.json" for n in BACKUPS})):
        base = ROOT / folder
        actual = {p.relative_to(base).as_posix() for p in base.rglob("*") if p.suffix.lower() == ".json"}
        require(actual == expected, f"{folder}: unexpected or missing JSON files")
    require(not any(ROOT.glob("incy-backup-*.json")), "Remove local backups from the repository root")
    profiles = load_profiles()
    versions = {n: check_backup(ROOT / "backup" / f"{n}.json", platform) for n, platform in BACKUPS.items()}
    check_links(profiles)
    check_markdown(profiles, versions)
    print("Validation OK")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError) as error:
        raise SystemExit(str(error))
