"""idlefree-seed: references and type detection. Nothing leaves the process: the SSM and HTTP calls are replaced.
The sample credentials are assembled from pieces so no scanner takes this file for a leak."""
import json

import pytest

import idlefree_seed as s

AK = "AKIA" + "IOSFODNN7EXAMPLE"
SK = "wJalrXUtnFEMI/K7MDENG/" + "bPxRfiCYEXAMPLEKEY"
GH = "ghp_" + "a1B2" * 9
ANT = "sk-ant-" + "api03-" + "x" * 30


@pytest.fixture
def world(monkeypatch):
    """A fake SSM (name -> value) and a fake Vault (url -> body); calls are recorded."""
    w = {"ssm": {}, "vault": {}, "calls": []}

    def ssm_get(name):
        w["calls"].append(("ssm", name))
        return w["ssm"][name]

    def http_json(url, headers):
        w["calls"].append(("vault", url, headers.get("X-Vault-Token")))
        return w["vault"][url]

    monkeypatch.setattr(s, "_ssm_get", ssm_get)
    monkeypatch.setattr(s, "_http_json", http_json)
    return w


def test_plain_value_is_returned_unchanged(world):
    assert s.resolve("just a value") == "just a value"
    assert world["calls"] == []


def test_ssm_reference(world):
    world["ssm"]["/vault/token"] = "tok"
    assert s.resolve("ssm:/vault/token") == "tok"
    assert s.resolve("ssm:vault/token/") == "tok"  # same normalising as terraform's components/secret


@pytest.mark.parametrize("url, path, address", [
    ("vault.example.com", "leakfree", "https://vault.example.com/v1/kv/data/leakfree"),    # bare host, bare name
    ("http://127.0.0.1:8200", "leakfree", "http://127.0.0.1:8200/v1/kv/data/leakfree"),     # a scheme is kept
    ("https://vault.example.com/", "secret/data/ai/openai", "https://vault.example.com/v1/secret/data/ai/openai"),
    ("vault.example.com", "/kv/data/team/x/", "https://vault.example.com/v1/kv/data/team/x"),  # a path is not touched
])
def test_vault_address(url, path, address):
    assert s.vault_url(url, path) == address


def test_vault_reference_with_every_field_in_ssm(world):
    world["ssm"].update({"/vault/url": "http://127.0.0.1:8200", "/vault/token": "tok\n", "/vault/path": "leakfree"})
    world["vault"]["http://127.0.0.1:8200/v1/kv/data/leakfree"] = {"data": {"data": {"token": GH}, "metadata": {}}}
    assert s.resolve("vault:ssm:/vault/url,ssm:/vault/token,ssm:/vault/path") == GH
    assert world["calls"][-1] == ("vault", "http://127.0.0.1:8200/v1/kv/data/leakfree", "tok")


def test_vault_secret_with_several_fields_comes_back_as_json(world):
    world["vault"]["https://vault.example.com/v1/kv/data/aws"] = {
        "data": {"data": {"aws_access_key_id": AK, "aws_secret_access_key": SK}}}
    got = s.seed("vault:vault.example.com,tok,aws")
    assert (got.kind, got["access_key_id"], got["secret_access_key"]) == (s.AWS_KEY, AK, SK)


@pytest.mark.parametrize("ref", ["vault:host,token", "vault:host,,path", "vault:a,b,c,d"])
def test_vault_reference_needs_three_fields(world, ref):
    with pytest.raises(s.SeedError):
        s.resolve(ref)


def test_local_env(world):
    assert s.seed("local-env").kind == s.LOCAL_ENV
    assert world["calls"] == []


@pytest.mark.parametrize("value", [
    "%s:%s" % (AK, SK),
    "%s %s" % (AK, SK),
    json.dumps({"AccessKeyId": AK, "SecretAccessKey": SK}),
    "AWS_ACCESS_KEY_ID=%s\nAWS_SECRET_ACCESS_KEY=%s\n" % (AK, SK),
    "[default]\naws_access_key_id = %s\naws_secret_access_key = %s\n" % (AK, SK),
])
def test_sniff_aws_key(value):
    got = s.sniff(value)
    assert (got.kind, got["access_key_id"], got["secret_access_key"], got["session_token"]) == (s.AWS_KEY, AK, SK, None)


def test_sniff_temporary_aws_key_needs_its_session_token():
    temp = "ASIA" + AK[4:]
    got = s.sniff(json.dumps({"AccessKeyId": temp, "SecretAccessKey": SK, "SessionToken": "t" * 200}))
    assert got["session_token"] == "t" * 200
    with pytest.raises(s.SeedError):
        s.sniff("%s:%s" % (temp, SK))


def test_sniff_github_token():
    assert s.sniff(GH + "\n")["token"] == GH
    assert s.sniff(json.dumps({"token": GH})).kind == s.GITHUB_TOKEN
    assert s.sniff("github_pat_" + "A1_b" * 20).kind == s.GITHUB_TOKEN


def test_sniff_api_key():
    got = s.sniff(ANT)
    assert (got.kind, got["vendor"], got["key"]) == (s.API_KEY, "anthropic", ANT)
    assert s.sniff("sk-" + "p" * 40)["vendor"] == "openai"
    assert s.sniff(json.dumps({"api_key": "0123456789abcdef"}))["vendor"] == "unknown"


@pytest.mark.parametrize("value", ["", "   ", "hello world", AK])
def test_sniff_refuses_what_it_does_not_know(value):
    with pytest.raises(s.SeedError) as e:
        s.sniff(value)
    assert value.strip() == "" or value not in str(e.value)  # the value is never echoed


def test_repr_never_shows_values():
    assert SK not in repr(s.sniff("%s:%s" % (AK, SK)))
