<p align="center">
  <a href="README.md" lang="zh-CN">简体中文</a> · <a href="README.en.md" lang="en">English</a>
</p>

<p align="center"><img src="art/PetPlus.png" width="112" height="112" alt="Codex Pet Plus"></p>

<h1 align="center">Codex Pet Plus · Wuthering Waves companions</h1>

<p align="center">Share a desk with Cartethyia. Play a tune, follow a Codex task or save a moment in her journal.</p>

<p align="center"><a href="https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/v0.7.0"><img alt="Mac 0.7.0" src="https://img.shields.io/badge/macOS-0.7.0-47746c?style=flat-square"></a> <a href="https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/v0.4.3"><img alt="Windows 0.4.3" src="https://img.shields.io/badge/Windows-0.4.3-48679a?style=flat-square"></a> <a href="LICENSE"><img alt="MIT" src="https://img.shields.io/badge/code-MIT-b28353?style=flat-square"></a></p>

<p align="center"><a href="https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases">All releases</a> · <a href="docs/INSTALL-macOS.md">Mac install guide</a> · <a href="docs/WINDOWS.md">Windows guide</a> · <a href="CHANGELOG.md">Changelog</a></p>

## 📸 Interface preview

<p align="center"><img src="docs/qa/0.7.0/english.png" width="836" alt="The new home page for Cartethyia"></p>

<table>
<tr><td width="50%"><img src="docs/qa/0.7.0/work.png" alt="Work center"><br><b>Work center</b> · See which task needs you</td>
<td width="50%"><img src="docs/qa/0.7.0/usage.png" alt="Usage"><br><b>Usage</b> · From a daily chart down to one request</td></tr>
<tr><td><img src="docs/qa/0.7.0/memories.png" alt="Journal"><br><b>Journal</b> · Choose what she remembers</td>
<td><img src="docs/qa/0.7.0/shorekeeper.png" alt="Shorekeeper"><br><b>The Shorekeeper</b> · Every character has her own theme</td></tr>
</table>

Mac screenshots use fictional entries. See also [Motion atlas](docs/qa/0.7.0/shows.png) · [Art](docs/qa/0.7.0/art.png) · [Focus](docs/qa/0.7.0/focus.png) · [Storage](docs/qa/0.7.0/storage.png) · [Windows reply](docs/windows-qa/reply.png)

## ✨ Features in action

<p align="center"><img width="812" src="docs/qa/0.7.0/gestures.jpg" alt="Seven characters responding to a head stroke"></p>

### macOS 0.7.0

- **Seven companions.** Cartethyia comes with the app. Add Lily, Phrolova, Phoebe, Denia, the Shorekeeper and Sigrika individually. Each updated pack has 59 films including 20 selectable performances and 16 gaze directions. Try tracing the top of the character’s head back and forth, then letting her settle near the edge of your screen.
- **A journal for each character.** Pick a pace, favorite a performance and save a line from chat. Suggestions are opt-in and need confirmation. Relationships have five stages. No missed-day penalties or locked actions.
- **Work and focus.** A small badge points to a question, approval or error. The work center groups tasks by main turn. Start a focus timer with a to-do, hide the pet in meetings and catch up on return. Read-only SSH snapshots are optional, per host.
- **Usage without another app.** Click a turn receipt to see new input, cached input, output and observed requests. Open Settings → Usage for daily trends, task, provider and model views. Cost is an offline API-equivalent estimate. Unknown prices stay unpriced. Quota and invoices are separate.
- **Offline by default.** Local lines work without an account. If enabled, model chat and whispers send selected context to Codex or a compatible API. The Mac interface offers English and Simplified Chinese. Character writing, action names and some diagnostics remain in Chinese.

[0.5.0–0.7.0 changes](docs/RELEASE-0.7.0.md) · [Usage definitions](docs/USAGE-0.7.0.md) · [Animation checks](docs/QA-0.7.0.md)

### Windows 0.4.3

Windows includes Cartethyia in standard quality. The web stage shares those files. Choose portable 2K for desktop playback or download the original transparent MOV for export. The Advanced tab offers storage, updates, migration and diagnostics. Keep your unencrypted .petbackup private. [Watch all seven Windows companions alongside the Mac references](docs/qa/windows-0.4.3/README.md)

## 🔌 Codex plugin

The local **pet-plus** plugin listens for turn, tool and approval events through Codex hooks so Cartethyia can react. You can review the plugin commands in **Codex Settings → Hooks**. Three local MCP tools are available from a Codex chat.

| Tool | What it does |
| --- | --- |
| `pet_status` | Read the latest work state observed by the main pet profile. |
| `pet_remind` | Schedule a reminder with a message and a due time that includes a time zone. It can link back to the current Codex chat. |
| `pet_complete` | Mark a reminder as done using the ID returned when it was created. |

> “Use pet-plus to remind me in 20 minutes to check the test results. Link the reminder to this chat.”

## 💻 System requirements

| Platform | Requirements | Release |
| --- | --- | --- |
| Mac | Apple Silicon · macOS 27.2+ | **0.7.0** |
| Windows | x64 · Windows 10 1809 (17763)+ / Windows 11 | **0.4.3** |

Codex work events require a locally installed Codex with plugin support. Windows N also needs the Media Feature Pack.

## 📥 Installation

| Platform | GitHub Releases download | Checksum |
| --- | --- | --- |
| macOS | [Codex Pet Plus 0.7.0 · DMG](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.7.0/Codex-Pet-Plus-0.7.0-macOS-arm64.dmg) | [SHA-256](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.7.0/Codex-Pet-Plus-0.7.0-macOS-arm64.dmg.sha256) |
| Windows x64 | [Download Windows 0.4.3 · 224.1 MiB](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.4.3/Codex-Pet-Plus-0.4.3-Windows-x64-Setup.exe) | [Windows SHA-256](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/download/v0.4.3/Codex-Pet-Plus-0.4.3-Windows-x64-Setup.exe.sha256) |

**Mac** · Verify the checksum. Quit all copies and back up your data before upgrading. Drag the app into Applications or replace the old copy in its original location. Open it there and complete setup. Existing optional characters can be updated separately in Characters. Ad hoc signed, without Apple notarization. [Install, roll back and uninstall](docs/INSTALL-macOS.md)

**Windows**　Quit all pet windows and back up your data. Verify the SHA-256 and double-click the unsigned EXE. Install over 0.4.2 under the same Windows account to keep personas, model settings, conversations, memories, shortcuts and reminders. Windows N editions need the Media Feature Pack. Open the app again from Start to reach Settings. Uninstall from **Settings → Apps → Installed apps**. [Installation, rollback and removal](docs/WINDOWS.md) · [Windows on-device verification](docs/QA-WINDOWS-0.4.3.md)

## 🗂️ Project structure

```text
art/         Character sprite sheets, app icons and animation clips
characters/  Offline library cards, optional pack sources, public update catalog and hashes
  film/      Movie timing, handoff points and generation recipes
src/         Native macOS UI and services for events, chat and reminders
  Journal.swift     Character journals, memory and gestures
  Work.swift        Tasks, focus and meetings
  metrics.py        Local request counters and rollups
  maintenance.py  Mac pack installation, storage and diagnostics
  vault.py        Portable profile backups and restore
  distribution.py Signed catalogs and resumable downloads
  mcp.py     The three pet-plus MCP tools
  web/       Optional local browser stage and bubble illustrations
windows/     Windows UI, named pipes and Inno Setup installer
scripts/     macOS build, packaging, plugin registration and QA scripts
examples/    Sample settings and custom animation pack configuration
tests/       Turn attribution, chat, usage and desktop interaction tests
docs/        User guides, release notes, platform tests and screenshots
```

Further reading in Chinese · [macOS user guide](docs/GUIDE-macOS.md) · [Windows user guide](docs/WINDOWS.md) · [Architecture](ARCHITECTURE.md) · [Changelog](CHANGELOG.md)

## 📄 License

The project's original software is licensed under the **MIT License**. The seven companions are characters from Kuro Games’ *Wuthering Waves*. The character illustrations, icons and derived animations remain subject to their respective rights. Bundled runtimes, models and third-party components carry their own licenses. [MIT License](LICENSE) · [Artwork and dependency notices](NOTICE) · [Windows third-party licenses](windows/THIRD-PARTY.txt)
