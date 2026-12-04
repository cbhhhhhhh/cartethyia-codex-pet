# 0.4.2 · Mac 实录与验收数据

每行都是这一版在 macOS 透明窗口里的实际播放。测试程序发送点播、指针和工作事件，录制只包含测试窗口。网页展示版缩小到 416 × 416，保留原有采样帧及时间。完整的 2048 × 2048 分章演示在各角色 Release 中。

The recordings show native Mac windows responding to scripted inputs. Each recording keeps the captured frames at a smaller display size. Open the matching JSON file for request times and displayed actions. Each character release also provides the full-resolution chapter preview.

| 伙伴 | 连续点播 | 移动视线 | 工作和审批 | 睡眠 | 数据 |
| --- | --- | --- | --- | --- | --- |
| 卡提希娅 | [Handoff](cartethyia/handoff.mp4) | [Gaze](cartethyia/gaze.mp4) | [Work](cartethyia/work.mp4) | [Sleep](cartethyia/sleep.mp4) | [播放](cartethyia/runtime.json) · [影片](cartethyia/media.json) |
| 莉莉 | [Handoff](lily/handoff.mp4) | [Gaze](lily/gaze.mp4) | [Work](lily/work.mp4) | [Sleep](lily/sleep.mp4) | [播放](lily/runtime.json) · [影片](lily/media.json) |
| 弗洛洛 | [Handoff](phrolova/handoff.mp4) | [Gaze](phrolova/gaze.mp4) | [Work](phrolova/work.mp4) | [Sleep](phrolova/sleep.mp4) | [播放](phrolova/runtime.json) · [影片](phrolova/media.json) |
| 菲比 | [Handoff](phoebe/handoff.mp4) | [Gaze](phoebe/gaze.mp4) | [Work](phoebe/work.mp4) | [Sleep](phoebe/sleep.mp4) | [播放](phoebe/runtime.json) · [影片](phoebe/media.json) |
| 达妮娅 | [Handoff](denia/handoff.mp4) | [Gaze](denia/gaze.mp4) | [Work](denia/work.mp4) | [Sleep](denia/sleep.mp4) | [播放](denia/runtime.json) · [影片](denia/media.json) |
| 守岸人 | [Handoff](shorekeeper/handoff.mp4) | [Gaze](shorekeeper/gaze.mp4) | [Work](shorekeeper/work.mp4) | [Sleep](shorekeeper/sleep.mp4) | [播放](shorekeeper/runtime.json) · [影片](shorekeeper/media.json) |
| 西格莉卡 | [Handoff](sigrika/handoff.mp4) | [Gaze](sigrika/gaze.mp4) | [Work](sigrika/work.mp4) | [Sleep](sigrika/sleep.mp4) | [播放](sigrika/runtime.json) · [影片](sigrika/media.json) |

`media.json` 记录每段透明原片的摘要、帧数与抽检指标。画面差值由缩小后的相邻画面计算，用于定位需要复看的帧。道具进出画面、转身和跑跳也会产生较大差值。窗口实录和指标都不能保证每帧绘画无误。

## 在 Mac 上复测一位角色

先从对应角色的 Release 下载并校验 `.petpack`，将它解压到独立文件夹。以下命令在仓库根目录运行，将第一行替换成该文件夹的绝对路径。需要 macOS 27.2 或更新版本、Apple 芯片和 Swift 工具链。录制时会出现一个忽略鼠标的测试窗口。请依次运行，避免多个录制进程同时占用系统采样服务。

```sh
pack=/path/to/unpacked-role
bash tests/macos-film.sh "$pack"
out="$PWD/.build/film-test"
export PET_PLUS_HOME="$out/home" CODEX_HOME="$out/codex" PET_PLUS_SAMPLE_WINDOW=1
export FILM_TEST_ROLE=$(/usr/bin/plutil -extract id raw -o - "$pack/character.json")
dest=$(mktemp -d "$out/recording.XXXXXXXX")
echo "$dest"
for scene in record record-gaze record-work record-sleep; do
  timeout 95 "$out/check" "$scene" "$dest/$scene.mp4" || break
done
```

录制可按需停止。每个 MP4 旁的 JSON 记录收到请求的时刻及播放器切入的帧。采样频率与动画帧率不同，同一显示帧可能被采到多次。

[返回验收报告](../../QA-0.4.2.md)
