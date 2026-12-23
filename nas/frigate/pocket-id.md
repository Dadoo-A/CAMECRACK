# Pocket ID sign-in for Frigate

Frigate 0.18 has no OIDC of its own. It can only trust identity headers from a proxy, and only once its
own login is turned off, which would break clients that use `POST /api/login` (scripts, apps).

So Frigate's login stays on, and one extra address, `/sso`, opens a Frigate session:

```
/login ── "Pocket ID" button ──> /sso ── Tinyauth ──> Pocket ID (passkey)
                                  └─ allowed: NPMplus signs in to Frigate as `pocketid` (admin)
                                     and hands the session cookie to the browser
```

- Frigate trusts no identity header, so there is none to forge. Only a valid session opens it.
- The plugin, `/api/login`, `/ws` and the streams are untouched.
- Pocket ID down: use the user and password form, still on the same page.
- Anyone Tinyauth lets in becomes a Frigate admin. Keep `TINYAUTH_OAUTH_WHITELIST` to your own address.
- The password of `pocketid` is stored in the NPMplus configuration, and in its backups. Use a random one
  that is used nowhere else.
- A session lasts as long as `auth.session_length` (24 h by default) and renews itself while in use.
  To end them all, change the password of `pocketid` in Frigate **and** in `/sso`. A session that does not
  need renewing yet stays valid until then.

## Set up

NPMplus must already have `AUTH_REQUEST_TINYAUTH_UPSTREAM`.

1. Frigate, **Settings > Users**: add `pocketid`, role `admin`, with a random password of 32 letters and
   digits. No other character: quotes, `\` and `$` would break the block below.
2. NPMplus, proxy host of Frigate, **Custom locations**: add the two below. On each one, scheme `http`, host
   `127.0.0.1`, port `8971`. **Access list: keep "global"**, which reuses the host's LAN ONLY list. Never
   pick "public".

| Path | Match | Auth Request | Custom configuration |
| --- | --- | --- | --- |
| `/sso` | exact (`=`) | Tinyauth | [`npmplus-sso.conf`](npmplus-sso.conf), with the real password |
| `/login` | exact (`=`) | none | [`npmplus-login.conf`](npmplus-login.conf) |

Leave the Auth Request of the host itself on none.

## Undo

Delete both locations, then the `pocketid` user in Frigate. Nothing else was changed.
