# OpenTofu modules

Reusable modules only. Environments (account IDs, bucket names, state
backends, provider credentials) live in the private instance repository,
which references a module here by commit:

```hcl
module "example" {
  source = "git::https://github.com/geoffdavis/homelab-iac.git//tofu/modules/<name>?ref=<full commit sha>"
}
```
