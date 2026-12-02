# 0.3.1 动作原稿与编排

`roles.json` 保存五位可下载角色的人设、工作台词和插画主题。`repertoire.json` 列出各角色的 96 段动作。安装和编译应用均直接使用仓库中的成品图集。

为重绘某一动作或重做图集，可以从 [v0.3.1 Release](https://github.com/cbhhhhhhh/cartethyia-codex-pet/releases/tag/v0.3.1) 另外下载 `Codex-Pet-Plus-0.3.1-motion-artwork.zip` 和同名 SHA-256 校验文件。压缩包中的 `authored/<role>/` 是透明绘制原稿，`masters/` 是五位新角色定妆图。原稿的角色与图像权利说明见 [NOTICE](../../NOTICE)。

在安装了 Pillow、NumPy 和 OpenCV 的 Python 环境中，从仓库根目录运行下面的命令。`legacy031` 用来取出 0.3.0 卡提和莉莉原本的关键姿势。将最后的角色 ID 替换为其他角色即可单独制作。

```sh
mkdir -p .build/author031
unzip Codex-Pet-Plus-0.3.1-motion-artwork.zip -d .build/author031
git worktree add --detach .build/legacy031 v0.3.0
python3 scripts/compile-motion031.py --assets .build/author031/authored --masters .build/author031/masters --legacy .build/legacy031/art/pets --stage .build/author031/stage --publish-tree lily
python3 tests/audit_motion031.py --out .build/author031/report.json --proof .build/author031/proofs lily
```

`drawnCels` 保存实际画出的姿势编号。其余位移帧仅将完整画面平移整数像素。点播样片直接读取成品图集和 20 Hz 时间表，可用 `scripts/render-motion031.py` 复现。审核时同时看深、浅背景与连续点播的收势。
