# idlefree-seed

[中文](README.zh.md)

**Runtime secret references and seed sources for the [IdleFree](https://cloudformer.github.io/) series, one shared
copy.** A running program is handed a reference instead of a secret, and reads the secret itself, with its own
permissions, at the moment it needs it.

> Status: the name is reserved and the repository is a skeleton (0.0.1). The interface below is the design; the code
> follows in 0.1.0.

## What it resolves

| Given | It does |
|---|---|
| a plain value | returns it unchanged |
| `ssm:/<parameter>` | reads that SSM parameter (String or SecureString) with the runtime's own IAM role |
| `vault:<url>,<credential>,<path>` | reads that secret from Vault (KV v2). Each of the three fields may itself be `ssm:/<parameter>` |
| `local-env` | no secret to fetch: use the runtime's own ambient credentials |

It is the runtime twin of the Terraform component `components/secret` in
[terraform-aws-infra](https://github.com/cloudformer/terraform-aws-infra): the same `value or ssm:/<parameter>`
convention, read when the program runs instead of when Terraform runs.

## Seeds

A *seed* is the credential a scanning agent starts from. Once fetched, the package works out what it is, so the
caller does not declare a type: a GitHub token, an AWS access key pair, or an API key.

## Who calls it

Other packages, as a library: the IdleFree agents that run on Lambda (leakfree first). It has no CLI and no server.

## Install

```sh
pip install idlefree-seed          # standard library only
pip install "idlefree-seed[aws]"   # with boto3, outside a Lambda runtime
```

## License

MIT
