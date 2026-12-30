# idlefree-seed

[English](README.md)

**[IdleFree](https://cloudformer.github.io/) 系列的运行时密钥引用与 seed 来源,公用一份。** 程序拿到的是一个引用而不是
密钥本身,在需要的那一刻用自己的权限去读。

```python
import idlefree_seed as seed

token = seed.resolve("ssm:/vault/token")                       # 引用 -> 值
cred = seed.seed("vault:vault.example.com,ssm:/vault/token,leakfree")
cred.kind                                                      # "aws-key" | "github-token" | "api-key" | "local-env"
cred["access_key_id"], cred["secret_access_key"]               # 该类型的字段
```

## 解析什么

| 给它 | 它做什么 |
|---|---|
| 普通值 | 原样返回 |
| `ssm:/<parameter>` | 用运行时自己的 IAM 角色读这个 SSM 参数(String 或 SecureString) |
| `vault:<url>,<credential>,<path>` | 用这个 token 从 Vault(KV v2)读这个 secret。三个字段各自都可以再写成 `ssm:/<parameter>` |
| `local-env` | 不取密钥:用运行时自带的凭证 |

它是 [terraform-aws-infra](https://github.com/cloudformer/terraform-aws-infra) 里 Terraform 组件
`components/secret` 的运行时对应物:同一个“值本身,或 `ssm:/<parameter>`”约定,只是在程序运行时读,而不是在 Terraform
运行时读。

### `vault:` 的三个字段

| 字段 | 规则 |
|---|---|
| url | 裸 host 补 `https://`;带协议的值(`http://127.0.0.1:8200`)原样使用 |
| credential | Vault token |
| path | 只有名称时读 `kv/data/<name>`;带 `/` 的路径原样使用(`secret/data/ai/openai`) |

secret 只有一个字段时,解析结果是该字段的值;有多个字段时,是整个 secret 的 JSON。

## Seed

*seed* 是扫描类 agent 的起点凭证。`seed()` 取到之后判断它是什么,调用方不用声明类型。认不出来的值会报错
(`SeedError`),并且任何值都不会出现在报错或 repr 里。

| 类型 | 识别方式 | 字段 |
|---|---|---|
| `aws-key` | `AKIA…` / `ASIA…` 加 40 位 secret,格式可以是 `id:secret`、JSON、env 行或 credentials 文件 | `access_key_id`、`secret_access_key`、`session_token` |
| `github-token` | `ghp_` `gho_` `ghu_` `ghs_` `ghr_` `github_pat_` | `token` |
| `api-key` | 已知前缀(Anthropic、OpenAI、Google、Slack、Hugging Face),或名为 `api_key` / `key` / `token` 的字段 | `key`、`vendor` |
| `local-env` | seed 写成 `local-env` | 无:用运行时自带的凭证 |

## 权限

`ssm:` 用运行时自己的角色读:给它该参数的 `ssm:GetParameter`;参数是用客户密钥加密的 SecureString 时再加
`kms:Decrypt`。`vault:` 需要运行时能访问到 Vault 地址。

## 谁调用它

其他包,作为库使用:跑在 Lambda 上的 IdleFree agent(leakfree 最先)。没有 CLI,也没有服务端。

## 安装

```sh
pip install idlefree-seed          # 仅标准库
pip install "idlefree-seed[aws]"   # 带 boto3,用于 Lambda 运行时之外
```

## 许可

MIT
