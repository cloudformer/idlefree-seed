"""idlefree-seed — runtime secret references and seed sources for the IdleFree series, one shared copy.

A running program is handed a reference instead of a secret and reads the secret itself, with its own
permissions, when it needs it:

    resolve("plain value")                          -> "plain value"
    resolve("ssm:/vault/token")                     -> that SSM parameter (String or SecureString)
    resolve("vault:<url>,<credential>,<path>")      -> that Vault KV secret
        each of the three fields may itself be ssm:/<parameter>
        url         a bare host gets https://; a value with a scheme (http://127.0.0.1:8200) is used as it is
        credential  the Vault token
        path        a bare name reads kv/data/<name>; a path with a "/" is used exactly as given

A seed is the credential a scanning agent starts from. seed() fetches it and works out what it is, so the caller
declares no type:

    seed("local-env")           -> Credential("local-env")       the runtime's own ambient credentials
    seed("ssm:/leakfree/seed")  -> Credential("aws-key", ...) | Credential("github-token", ...) | Credential("api-key", ...)

Standard library only; boto3 is needed for ssm: (a Lambda runtime has it). No value is ever put in an error
message or a repr.
"""
import json
import re
import urllib.error
import urllib.request

__version__ = "0.1.0"

LOCAL_ENV = "local-env"
AWS_KEY = "aws-key"
GITHUB_TOKEN = "github-token"
API_KEY = "api-key"

VAULT_DEFAULT_MOUNT = "kv/data"  # where a bare secret name is read from
TIMEOUT = 10


class SeedError(Exception):
    """A reference that cannot be read, or a value that is no credential this package knows."""


class Credential:
    """What a seed turned out to be: kind (one of the constants above) and its fields.

    local-env     {}
    aws-key       access_key_id, secret_access_key, session_token (None when absent)
    github-token  token
    api-key       key, vendor ("anthropic", "openai", ... or "unknown")
    """

    def __init__(self, kind, **fields):
        self.kind = kind
        self.fields = fields

    def __getitem__(self, name):
        return self.fields[name]

    def __repr__(self):  # never the values
        return "Credential(%r, %s)" % (self.kind, ", ".join(sorted(self.fields)) or "-")


# ---- reading: the two calls that leave the process; tests replace them ----

def _ssm_get(name):
    try:
        import boto3
    except ImportError:
        raise SeedError("ssm: needs boto3 (pip install 'idlefree-seed[aws]')")
    try:
        return boto3.client("ssm").get_parameter(Name=name, WithDecryption=True)["Parameter"]["Value"]
    except Exception as e:
        raise SeedError("ssm:%s cannot be read (%s)" % (name, type(e).__name__))


def _http_json(url, headers):
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise SeedError("vault answered %d for %s" % (e.code, url))
    except Exception as e:
        raise SeedError("vault cannot be reached at %s (%s)" % (url, type(e).__name__))


# ---- references ----

def _ssm(ref):
    return _ssm_get("/" + ref[len("ssm:"):].strip().strip("/"))


def _field(value):
    """One field of a vault: reference: the value itself, or ssm:/<parameter>."""
    value = value.strip()
    return _ssm(value).strip() if value.startswith("ssm:") else value


def vault_url(url, path):
    """The address a vault: reference reads, from its url and path fields (already resolved)."""
    if "://" not in url:
        url = "https://" + url
    path = path.strip("/")
    if "/" not in path:
        path = VAULT_DEFAULT_MOUNT + "/" + path
    return url.rstrip("/") + "/v1/" + path


def _vault(ref):
    parts = ref[len("vault:"):].split(",")
    if len(parts) != 3 or not all(p.strip() for p in parts):
        raise SeedError("vault: takes three fields: vault:<url>,<credential>,<path>")
    url, token, path = (_field(p) for p in parts)
    body = _http_json(vault_url(url, path), {"X-Vault-Token": token})
    data = body.get("data") if isinstance(body, dict) else None
    if isinstance(data, dict) and isinstance(data.get("data"), dict):  # KV v2 wraps the secret once more
        data = data["data"]
    if not isinstance(data, dict) or not data:
        raise SeedError("vault secret at %s is empty" % path)
    if len(data) == 1:  # one field: its value is the secret
        value = next(iter(data.values()))
        return value if isinstance(value, str) else json.dumps(value)
    return json.dumps(data)


def resolve(ref):
    """The value behind a reference: a plain value unchanged, ssm:/<parameter>, or vault:<url>,<credential>,<path>."""
    if not isinstance(ref, str):
        raise SeedError("a reference is a string")
    if ref.startswith("ssm:"):
        return _ssm(ref)
    if ref.startswith("vault:"):
        return _vault(ref)
    return ref


# ---- what is it ----

_AWS_ID = re.compile(r"(?<![A-Z0-9])(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Z0-9])")
_AWS_SECRET = re.compile(r"(?<![A-Za-z0-9/+])[A-Za-z0-9/+]{40}(?![A-Za-z0-9/+])")
_GITHUB = re.compile(r"(?<![A-Za-z0-9_])(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})(?![A-Za-z0-9_])")
_API_KEYS = (  # (vendor, pattern); the first that matches names it
    ("anthropic", re.compile(r"(?<![A-Za-z0-9_-])sk-ant-[A-Za-z0-9_-]{20,}")),
    ("openai", re.compile(r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{20,}")),
    ("google", re.compile(r"(?<![A-Za-z0-9_-])AIza[A-Za-z0-9_-]{35}")),
    ("slack", re.compile(r"(?<![A-Za-z0-9_-])xox[abprs]-[A-Za-z0-9-]{10,}")),
    ("huggingface", re.compile(r"(?<![A-Za-z0-9_])hf_[A-Za-z0-9]{30,}")),
)
_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_.-]*)\s*[=:]\s*(.*?)\s*$")


def _named(text):
    """The name -> value pairs in a value: a JSON object, or KEY=VALUE / KEY: VALUE lines. Names are
    lower-cased with - _ . removed, so aws_session_token, AWS-SESSION-TOKEN and SessionToken are one."""
    pairs = {}
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if isinstance(data, dict):
        items = [(k, v) for k, v in data.items() if isinstance(v, str)]
    else:
        items = [m.groups() for m in map(_LINE.match, text.splitlines()) if m]
    for name, value in items:
        pairs[re.sub(r"[-_.]", "", name).lower()] = value.strip().strip("\"'")
    return pairs


def sniff(value):
    """What a fetched value is: an AWS access key pair, a GitHub token or an API key. Anything else is a SeedError."""
    if not isinstance(value, str) or not value.strip():
        raise SeedError("the seed is empty")
    text = value.strip()
    named = _named(text)

    key_id = _AWS_ID.search(text)
    if key_id:
        secret = _AWS_SECRET.search(text)
        if not secret:
            raise SeedError("an AWS access key id without its secret access key")
        token = next((v for k, v in named.items() if k.endswith("sessiontoken") or k == "token"), None)
        if key_id.group().startswith("ASIA") and not token:
            raise SeedError("a temporary AWS key (ASIA...) without its session token")
        return Credential(AWS_KEY, access_key_id=key_id.group(), secret_access_key=secret.group(),
                          session_token=token)

    github = _GITHUB.search(text)
    if github:
        return Credential(GITHUB_TOKEN, token=github.group())

    for vendor, pattern in _API_KEYS:
        found = pattern.search(text)
        if found:
            return Credential(API_KEY, key=found.group(), vendor=vendor)
    for name in ("apikey", "key", "token", "secret"):  # a named field with no prefix we know
        if named.get(name):
            return Credential(API_KEY, key=named[name], vendor="unknown")

    raise SeedError("not a credential this package knows (%d characters): expected an AWS access key pair, "
                    "a GitHub token or an API key" % len(text))


def seed(ref):
    """A seed, fetched and identified: local-env, or a reference (or the credential itself) that sniff() knows."""
    if isinstance(ref, str) and ref.strip() == LOCAL_ENV:
        return Credential(LOCAL_ENV)
    return sniff(resolve(ref))
