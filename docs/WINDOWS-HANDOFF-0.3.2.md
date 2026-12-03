# Windows Codex 同步任务 · v0.3.2

在 Windows 主机的 Codex 中粘贴下面整段文字。验收基准是公开标签 v0.3.2 的 Mac 实现和原速演示。

```text
在这台真实 Windows x64 主机上完成 Codex Pet Plus v0.3.2 移植，并在通过验收后补发 Windows 安装包。仓库为 https://github.com/cbhhhhhhh/cartethyia-codex-pet 。先 fetch main 和 tags，记录当前 Windows 工作树、已安装版本和未提交改动。在独立 codex/ 分支上，以本机实际可用的最新 Windows 版为升级起点。用 git show v0.3.2:<路径> 对照冻结的 Mac 基线。若本机 Windows 尚缺 0.3.1 的五位按需角色和角色库功能，把它们一起补齐。

1. 直接复用标签里的 src/web/phrases.js、src/web/motion.js 和七套 motion/{rig.json,body.webp,eyes.webp,props.webp,arm0.webp,arm1.webp}。读取角色库已有的两个内置包（卡提希娅、莉莉 1.2.1）和五个按需包（弗洛洛、菲比、达妮娅、守岸人、西格莉卡 1.1.1）。每段时长、手势、道具、画面层级、注视和中断行为以 Mac 的有序时间采样为准。第三方旧格式角色包继续支持图集播放。
2. 让 Windows 桌面浮层、Codex 窗内桌宠、角色库预览和本机网页舞台走同一套播放逻辑。用单调时钟驱动，按显示器刷新率提交画面。保持 288×312 设计坐标、锚点、每块原画的宽高比、单个头部图像和原有透明轮廓。画面采用清晰的刚性纹理。待机起势、自然结束、主回合恢复、相同动作重播、连续点两次或三次，都从实际正显示的姿态和速度接续。换道具时手先收起上一件再取下一件。七个角色用 armCels 播放左右各一幅从肩到指尖的整臂图。每一侧 197 格、每格 1.5°、每行 16 格，严格复用 motion.js 给出的纹理格、角度、坐标及顺序。整臂一次绘制，袖褶与指尖保持连贯。复现 yoke0/yoke1 的衣领遮挡，琴身和弓在双臂之间。按 Windows 渲染 API 的纹理坐标方向正确选择图集行，同时检验实时窗口、静置窗口、离屏导出和透明像素命中。展示双臂的窗口截图要与同一时刻的参考图对齐。按 tests/motion032/SurfaceParity.swift 的五个姿势，在已停稳及正在播放两种情况下实录窗口。七位合计 70 组对照，其中 28 组单独显示双臂，再查 14 个点击轮廓。对照真实窗口与同一时刻的导出图，记录 atlas 行序、手指握点和轮廓误差。分别读取大腿、小腿、鞋的锚点和鞋底轮廓，待机时双膝与脚踝纵向对齐，鞋尖正向平行，支撑脚不滑。两窗口同步，第二个窗口中途打开时加入当前动作。同步隐藏暂停、系统减少动态效果和像素命中测试，分别检查 Windows 100%、150% 和 200% 缩放。
3. 卡提「拉一段小提琴」保持 7.05 秒和六次运弓行程。演奏时有靠琴、回正、眨眼、发梢跟随，托琴指尖与持弓手保持接触。先看 docs/qa/0.3.2/arms-before-after.webp、surface-parity.json、standing-feet.webp 和 window-limbs.mp4，真机复现卡提踢毽、抬脚系鞋带、抬手和中途连续点播。检查抬脚同侧的毽子、鞋带与双掌、站立膝踝和鞋尖朝向。再看 docs/qa/0.3.2/violin-and-handoff.mp4 的两段，逐项复现完整收弓回待机，以及第二次演奏中途点「写下旅途一笔」。用同目录 window-violin.mp4 和 window-seven.mp4 查看 Mac 真实窗口的画面与节奏。再对照 seven-companions.mp4、motion.json、all-pairs.json、parity.json 和 docs/QA-0.3.2.md。围绕 Windows 正常入口录制原速视频，至少包含七位角色、一个自然结束和一个带道具的中断。逐帧查找跳帧、头部僵直、手肘翻向、道具漂移、人物重影和轮廓变形。用真实屏幕或窗口采集，并同时单测时钟和切换边界。
4. 运行 node tests/motion032.mjs、node tests/motion-anatomy032.mjs、node tests/motion-pairs032.mjs、node tests/motion-parity032.mjs。用 Windows 实际渲染器逐项检查 698 段点播、每位九种基础状态，以及内置互动。读取 parity.json 对照真实绘制层的位置、旋转、可见度和眼睑帧。覆盖工作状态、成功/失败/审批/中断、子智能体结束不会提前播主任务完成，多窗口、休眠恢复、拖动、DPI 与穿透。实测升级、回退、再升级及隔离档案卸载。保留人设、模型设置、聊天、记忆、快捷键和已下载角色，用户未下载的角色继续按需获取。
5. 用最终安装包在真实 Windows 图形桌面连续运行 ≥3,600 秒，记录 GUI 与后台进程标识、采样覆盖、空闲 CPU、内存趋势、崩溃与 Codex 可用性。若修复并重打包，从最终候选重新计时。完成 SHA-256 及安装器校验。把 Windows QA 结果、视频及双语 README 提交到现有库。只向同一个 v0.3.2 Release 追加 Windows x64 安装器和独立 SHA256SUMS-Windows.txt，保留已有 Mac 资产、校验文件、角色包、版本标签及历史。重新从 GitHub 下载并验证哈希，然后补上中英文下载链接。遇到平台限制，记录具体环境和未通过项目。最终给我可点击的 Release、安装包、校验与验收记录。
```
