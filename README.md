# idlefree-seed

[中文](README.zh.md)

**Runtime secret references and seed sources for the [IdleFree](https://cloudformer.github.io/) series, one shared
copy.** A running program is handed a reference instead of a secret, and reads the secret itself, with its own
permissions, at the moment it needs it.

```python
import idlefree_seed as seed

token = seed.resolve("ssm:/vault/token")                       # a reference -> its value
cred = seed.seed("vault:vault.example.com,ssm:/vault/token,leakfree")
cred.kind                                                      # "aws-key" | "github-token" | "api-key" | "local-env"
cred["access_key_id"], cred["secret_access_key"]               # the fields of that kind
```

## What it resolves

| Given | It does |
|---|---|
| a plain value | returns it unchanged |
| `ssm:/<parameter>` | reads that SSM parameter (String or SecureString) with the runtime's own IAM role |
| `vault:<url>,<credential>,<path>` | reads that secret from Vault (KV v2) with that token. Each of the three fields may itself be `ssm:/<parameter>` |
| `local-env` | no secret to fetch: use the runtime's own ambient credentials |

It is the runtime twin of the Terraform component `components/secret` in
[terraform-aws-infra](https://github.com/cloudformer/terraform-aws-infra): the same `value or ssm:/<parameter>`
convention, read when the program runs instead of when Terraform runs.

### The three fields of `vault:`

| Field | Rule |
|---|---|
| url | a bare host gets `https://`; a value with a scheme (`http://127.0.0.1:8200`) is used as it is |
| credential | the Vault token |
| path | a bare name reads `kv/data/<name>`; a path with a `/` is used exactly as given (`secret/data/ai/openai`) |

A secret with one field resolves to that field's value; one with several resolves to the whole secret as JSON.

## Seeds

A *seed* is the credential a scanning agent starts from. `seed()` fetches it and works out what it is, so the caller
declares no type. A value it cannot identify is an error (`SeedError`), and no value is ever echoed in an error or
a repr.

| Kind | Recognised by | Fields |
|---|---|---|
| `aws-key` | `AKIA…` / `ASIA…` with its 40-character secret, as `id:secret`, JSON, env lines or a credentials file | `access_key_id`, `secret_access_key`, `session_token` |
| `github-token` | `ghp_` `gho_` `ghu_` `ghs_` `ghr_` `github_pat_` | `token` |
| `api-key` | a known prefix (Anthropic, OpenAI, Google, Slack, Hugging Face), or a field named `api_key` / `key` / `token` | `key`, `vendor` |
| `local-env` | the literal seed `local-env` | none: use the runtime's own credentials |

## Permissions

`ssm:` is read with the runtime's own role: grant it `ssm:GetParameter` on the parameter, and `kms:Decrypt` when the
parameter is a SecureString under a customer key. `vault:` needs the Vault address to be reachable from the runtime.

## Who calls it

Other packages, as a library: the IdleFree agents that run on Lambda (leakfree first). It has no CLI and no server.

## Install

```sh
pip install idlefree-seed          # standard library only
pip install "idlefree-seed[aws]"   # with boto3, outside a Lambda runtime
```

## License

MIT
