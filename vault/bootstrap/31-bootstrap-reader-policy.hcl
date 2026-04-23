path "auth/token/lookup-self" {
  capabilities = ["read"]
}

path "auth/token/renew-self" {
  capabilities = ["update"]
}

path "sys/health" {
  capabilities = ["read"]
}

path "passcycler/data/bootstrap/users/*" {
  capabilities = ["read"]
}

path "passcycler/data/users/*" {
  capabilities = ["read"]
}

path "passcycler/metadata/bootstrap/users/*" {
  capabilities = ["read", "list"]
}

path "passcycler/metadata/users/*" {
  capabilities = ["read", "list"]
}
