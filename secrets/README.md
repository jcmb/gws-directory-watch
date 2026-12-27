# Secrets (gitignored contents)

- `client_secret.json` — OAuth Desktop client (People API / directory.readonly)
- `token.json` — created by `gws-directory-watch login`
- Optional LDAP certs if using `directory_backend: ldap`

Prefer env vars for passwords: `LDAP_BIND_PASSWORD`, `SMTP_PASSWORD`.

Do not commit these files.
