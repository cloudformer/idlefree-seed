# idlefree-seed

[English](README.md)

**[IdleFree](https://cloudformer.github.io/) 系列的运行时密钥引用与 seed 来源,公用一份。** 程序拿到的是一个引用而不是
密钥本身,在需要的那一刻用自己的权限去读。

> 状态:名字已保留,仓库目前是骨架(0.0.1)。下面的接口是设计,代码在 0.1.0 加入。

## 解析什么

| 给它 | 它做什么 |
|---|---|
| 普通值 | 原样返回 |
| `ssm:/<parameter>` | 用运行时自己的 IAM 角色读这个 SSM 参数(String 或 SecureString) |
| `vault:<url>,<credential>,<path>` | 从 Vault(KV v2)读这个 secret。三个字段各自都可以再写成 `ssm:/<parameter>` |
| `local-env` | 不取密钥:用运行时自带的凭证 |

它是 [terraform-aws-infra](https://github.com/cloudformer/terraform-aws-infra) 里 Terraform 组件
`components/secret` 的运行时对应物:同一个“值本身,或 `ssm:/<parameter>`”约定,只是在程序运行时读,而不是在 Terraform
运行时读。

## Seed

*seed* 是扫描类 agent 的起点凭证。取到之后由本包判断它是什么,调用方不用声明类型:GitHub token、AWS 访问密钥对,或
API key。

## 谁调用它

其他包,作为库使用:跑在 Lambda 上的 IdleFree agent(leakfree 最先)。没有 CLI,也没有服务端。

## 安装

```sh
pip install idlefree-seed          # 仅标准库
pip install "idlefree-seed[aws]"   # 带 boto3,用于 Lambda 运行时之外
```

## 许可

MIT
