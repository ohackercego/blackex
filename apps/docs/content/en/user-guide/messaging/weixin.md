---
sidebar_position: 15
title: "Weixin (WeChat)"
description: "Weixin (personal WeChat) moved out of Blackex core into the official weixin plugin, installed by default"
---

# Weixin (WeChat)

Blackex connects to [WeChat](https://weixin.qq.com/) (微信) personal accounts through Tencent's **iLink Bot API**. This is not WeCom (Enterprise WeChat); for that, see the [WeCom adapter](./wecom.md).

The Weixin gateway platform is no longer part of Blackex core. It ships as the official `weixin` plugin in [NousResearch/blackex-official-plugins](https://github.com/NousResearch/blackex-official-plugins/tree/main/weixin), maintained by Nous Research. The plugin repository has the full guide: access policies, media, context tokens and troubleshooting.

## Install

Nothing to do: the `weixin` plugin is installed automatically on every Blackex home. To reinstall it (for example after `blackex plugins remove weixin`):

```bash
blackex plugins install weixin
```

Plugins are installed per agent; use `blackex -p <profile> plugins install weixin` for another agent. Restart the gateway afterwards so it serves the platform.

## Setup

Setup is unchanged. Run `blackex gateway setup`, pick **Weixin**, and scan the QR code with WeChat to log in. The wizard saves the iLink credentials to your `.env`.

Every name stays the same: the `WEIXIN_*` environment variables (`WEIXIN_ACCOUNT_ID`, `WEIXIN_TOKEN`, `WEIXIN_BASE_URL`, `WEIXIN_DM_POLICY`, `WEIXIN_HOME_CHANNEL`, ...), the `platforms.weixin` block in `config.yaml`, the saved accounts under `weixin/accounts/` in your Blackex home, and the `blackex-weixin` toolset.

:::info[Upgrading from a release that bundled Weixin]
Nothing to do. `blackex update`, or the first start of each agent, installs the plugin from the catalog. Existing credentials, access policies and home channels keep working.
:::
