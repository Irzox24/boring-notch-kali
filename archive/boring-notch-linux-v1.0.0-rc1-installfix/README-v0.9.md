# Previous release notes: v0.9 Settings & Services

This document is retained as historical migration notes. For current installation, diagnostics, rollback and uninstall instructions, see `README.md`.

The v0.9 migration introduced user-only `boring-notch-audio.service` and `boring-notch-standalone.service` units, XDG autostart, application-menu integration, settings persistence and a backup marker at `${XDG_CONFIG_HOME:-~/.config}/boring-notch/service-install.json`.

The v1.0 installer preserves the existing canonical installation path so these service references remain valid. It verifies the v0.9.5 source before updating. Do not manually move the installed directory while managed services are active.
