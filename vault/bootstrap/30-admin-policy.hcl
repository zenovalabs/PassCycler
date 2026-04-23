path "auth/token/lookup-self" {
  capabilities = ["read"]
}

path "auth/token/renew-self" {
  capabilities = ["update"]
}

path "sys/health" {
  capabilities = ["read"]
}

path "sys/policies/password/passcycler-breakglass" {
  capabilities = ["create", "update", "read", "delete", "list"]
}

path "sys/auth" {
  capabilities = ["read"]
}

path "sys/auth/*" {
  capabilities = ["create", "read", "update", "delete", "sudo", "list"]
}

path "auth/approle/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "auth/userpass/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "identity/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "passcycler/data/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "passcycler/metadata/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}
