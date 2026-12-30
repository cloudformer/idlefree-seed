# Changelog

## 0.1.0

- First release. `resolve(ref)`: a plain value, `ssm:/<parameter>`, or `vault:<url>,<credential>,<path>` where each
  field may itself be `ssm:/<parameter>` (a bare host gets `https://`, a bare secret name reads `kv/data/<name>`).
- `seed(ref)` and `sniff(value)`: fetch a seed and identify it as `aws-key`, `github-token`, `api-key` or
  `local-env`. Values are never echoed in errors or reprs. Standard library only; boto3 for `ssm:`.

## 0.0.1

- Name reserved on PyPI; repository created with the package skeleton (`idlefree_seed/`, tests, CI).
