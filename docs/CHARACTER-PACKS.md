# Character packs · 角色包

Codex Pet Plus 0.3.0 uses schema version 1. The app, its local Codex plugin, and each character have separate versions. Cartethyia and Lily both start at 1.0.0. Open **角色库** in the menu bar or the pet menu. Select a card and an action to preview it. **切换到** changes your displayed character. **导入本地角色包** accepts a data-only `.petpack` file. **检查角色更新** reads the public GitHub catalog only when pressed. If a newer version exists, a second click downloads it.

Each pack contains `character.json` (stable ID, localized names, version, default persona, cover and action aliases), `pet.json`, `spritesheet.webp`, `display/`, `pet-plus.json`, `clips/`, `repertoire.json`, `behavior.json`, `gallery.json`, and `portraits/`. The ZIP-format distribution also includes SHA-256 hashes for individual files. The public index pins the download hash. Imported packs contain JSON, PNG and WebP only. They cannot register hooks, run commands or set API credentials.

The 192 × 208 cells in the base atlas use the Codex state order. Two additional rows hold 16 clockwise gaze directions starting at north. A clip defines a file, frame count, FPS and a timeline of zero-based frame indices. The public samples are buildable examples.

```sh
python3 -B src/characters.py export art/pets/lily Lily-1.0.0.petpack
python3 -B scripts/package-characters.py
```

A new version of an existing ID installs to a separate immutable directory and atomically selects it. Identical re-imports are idempotent. Older versions and conflicting content under an existing version number are rejected. A pack update preserves persona overrides, animation preferences, archived chats and memories. User data stays in the selected local profile. Loose standard Codex sprites in `~/.codex/pets` remain selectable.

## 本地目录

- `~/Library/Application Support/CodexPetPlus/characters/<id>/versions/<version>/` 保存导入或更新的角色包。随应用提供的初始版本位于应用资源中。
- `profiles/<profile>/characters/<id>/` 保存本角色的聊天、上下文记忆、自定义图和交互记录。旧版的卡提文件保留为升级前副本。
- `profiles/<profile>/config.json` 保存档案级位置、模型配置、当前角色及各角色的覆盖设置。角色切换会中断进行中的生成。工作事件、待办与同一任务的用量不随角色切换重置。

角色包的素材许可见 [NOTICE](../NOTICE)。应用代码使用 [MIT](../LICENSE)。
