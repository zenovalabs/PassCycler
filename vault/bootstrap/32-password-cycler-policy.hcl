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
  capabilities = ["create", "update", "read", "list"]
}

path "sys/policies/password/passcycler-breakglass/generate" {
  capabilities = ["read"]
}

path "passcycler/data/groups/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "passcycler/data/devices/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "passcycler/data/users/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "passcycler/data/bootstrap/users/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "passcycler/metadata/groups/*" {
  capabilities = ["read", "list"]
}

path "passcycler/metadata/devices/*" {
  capabilities = ["read", "list"]
}

path "passcycler/metadata/users/*" {
  capabilities = ["read", "list"]
}

path "passcycler/metadata/bootstrap/users/*" {
  capabilities = ["read", "list"]
}
