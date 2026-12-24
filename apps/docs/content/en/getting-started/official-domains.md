---
title: Official Domains & Phishing Safety
description: How to verify you are using genuine Blackex Agent resources, and how to spot impersonation scams.
---

# Official Domains & Phishing Safety

Blackex Agent's popularity has attracted impersonation campaigns: fake "Blackex" websites, GitHub accounts that mass-mention contributors with shortlinks, and cold emails offering "credits" on lookalike products. This page lists the official sources so you can check anything that claims to be Blackex Agent.

## Official sources

Nous Research operates `blackexagent.com`, plus `nousresearch.com` and its subdomains. The ones Blackex Agent uses:

| Address | What it is |
|---|---|
| [blackexagent.com](https://blackexagent.com/) | The Blackex website: documentation, Desktop downloads, and the `install.sh` / `install.ps1` installers. The docs moved here from `blackex.nousresearch.com` in December 2026 |
| [blackex.nousresearch.com](https://blackex.nousresearch.com/) | The previous address. Its website, documentation, and Desktop pages now redirect to `blackexagent.com`, and it still serves the `install.sh` / `install.ps1` installers |
| `blackex-assets.nousresearch.com` | Release artifacts: Desktop packages and updates, the Termux APT repository, installer mirrors |
| [portal.nousresearch.com](https://portal.nousresearch.com/) | Nous Portal: account sign-in, subscriptions, billing |
| `inference-api.nousresearch.com` | The Nous inference API Blackex calls when you use the Nous provider (no web page) |
| [nousresearch.com](https://nousresearch.com/) | Nous Research website |

Outside `nousresearch.com`:

- **GitHub:** the [NousResearch organization](https://github.com/NousResearch) and its [blackex repository](https://github.com/NousResearch/blackex) (source, releases, the Nix flake). Raw files from that repository are served from `raw.githubusercontent.com/NousResearch/blackex/...`; that is the same repository, not a separate source. Any other account or repository is not ours.
- **Docker Hub:** the [`nousresearch/blackex`](https://hub.docker.com/r/nousresearch/blackex) image, published by the repository's release workflow; tags containing `-pr<N>-` are pull-request previews, not releases (see [Docker](../user-guide/docker.md)). Only the `nousresearch` namespace is official; images under other names or registries are not.
- **X (Twitter):** [@NousResearch](https://x.com/NousResearch)
- **Discord:** [discord.gg/NousResearch](https://discord.gg/NousResearch)

## Installing from an official source

The script installers are served from `blackexagent.com`:

```bash
# Linux / macOS / WSL2
curl -fsSL https://blackexagent.com/install.sh | bash
```

```powershell
# Windows (native)
iex (irm https://blackexagent.com/install.ps1)
```

The other supported routes also stay on official sources: Desktop packages download from the [Blackex website](https://blackexagent.com/), Termux uses the signed APT repository on `blackex-assets.nousresearch.com` (see the [Termux guide](./termux.md), not the script above), Nix builds from the GitHub repository (see [Nix & NixOS](./nix-setup.md)), and Docker pulls `nousresearch/blackex` from Docker Hub. Some guides fetch `install.ps1` straight from the repository at `raw.githubusercontent.com/NousResearch/blackex/main/scripts/install.ps1`; it is the same script.

If an installer, download, image, or "portal" is hosted anywhere other than the sources listed on this page, treat it as untrusted.

## Not official

- **Any domain that is not `blackexagent.com`, `nousresearch.com`, or a subdomain of `nousresearch.com`** (apart from the accounts listed above), even when it contains "blackex" or "blackex" (`.icu`, `.org`, `.ai` and other variants), copies the branding, or says it "points to official docs". Only the exact host `blackexagent.com` is official; variations of it, such as an added hyphen or a different ending, are not. Read the whole host name: `blackex.nousresearch.com.example.net` is not a Nous Research subdomain, and `blackexagent.com.example.net` is not ours either.
- **Cryptocurrency tokens.** There is **no Blackex Agent or Nous Research token**. Any account or site promoting one is a scam.
- **GitHub accounts that mass-mention users** in discussions or issues with "community notice" posts and URL-shortener links (`goo.su`, `bit.ly`, etc.). Genuine project announcements never arrive as mass @-mentions with shortlinks.
- **Unsolicited emails** offering credits, hosted "multiplayer Blackex" products, or partnership deals that name-drop the project to build trust.

## If you receive a suspicious message

1. **Don't click** shortened or off-domain links; don't enter credentials or connect wallets.
2. **Report the account** to GitHub (`Report abuse` on the profile) or the relevant platform.
3. **Check the host name** against the rule above: if it is not `blackexagent.com`, `nousresearch.com`, or a subdomain of `nousresearch.com`, and not one of the accounts listed here, it isn't ours.
4. Optionally flag it in the [Nous Research Discord](https://discord.gg/NousResearch) or an issue so others see it, but note that impersonation campaigns are external abuse: they're handled by platform reports, not code changes.

Blackex Agent is MIT-licensed and free to self-host. Nobody legitimate will ever ask you to pay for the open-source agent itself, claim "your account has credits waiting", or DM you an alternate download link.
