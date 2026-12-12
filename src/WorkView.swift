import SwiftUI

struct MiniDesk: View {
  @ObservedObject var s: CompanionState
  @ObservedObject var d: WorkDesk
  let host: Host
  let brief: Bool
  var rows: [WorkRow] { brief ? d.brief : d.rows.filter { $0.live || $0.attention } }
  var body: some View {
    VStack(alignment: .leading, spacing: 8) {
      HStack {
        Text(brief ? s.l("离开期间", "While away") : s.l("工作动态", "Work now")).bold()
        Text("\(rows.count)").foregroundStyle(.secondary)
        Spacer()
        Button {
          host.deskPanel?.orderOut(nil)
        } label: {
          Image(systemName: "xmark")
        }
      }
      Divider()
      ForEach(rows.prefix(3)) { r in
        Button {
          if r.host.isEmpty { host.visit(r) } else { host.openDesk() }
        } label: {
          HStack {
            Image(systemName: r.symbol).foregroundStyle(r.attention ? Color.orange : s.accent)
            Text(r.task.isEmpty ? r.title(s) : r.task).lineLimit(1).truncationMode(.middle)
            Spacer()
            Text(r.label(s)).font(.caption).bold()
          }.contentShape(Rectangle())
        }
      }
      Spacer(minLength: 0)
      Button {
        host.openDesk()
      } label: {
        Label(s.l("查看全部任务", "All tasks"), systemImage: "arrow.up.right.circle.fill")
      }.foregroundStyle(s.accent)
    }.buttonStyle(.plain).font(.system(size: 13, design: .rounded)).padding(14)
      .frame(width: 292, height: 186).background(
        .regularMaterial, in: RoundedRectangle(cornerRadius: 18))
  }
}

struct WorkView: View {
  @ObservedObject var s: CompanionState
  @ObservedObject var d: WorkDesk
  let host: Host
  @CPPState var filter = 0
  @CPPState var search = ""
  @CPPState var task = ""
  @CPPState var todo = ""
  @CPPState var hostName = ""
  @CPPState var warn = ""
  @CPPState var minutes = 25
  @CPPState var confirm = false
  @CPPState var due = Date().addingTimeInterval(3600)
  @CPPState var timed = false
  var embeddedFocus = false
  var content: [WorkRow] {
    d.rows.filter { r in
      let include = [true, r.live, r.unread, !r.live && !r.thread.isEmpty, !r.host.isEmpty][filter]
      return include
        && (search.isEmpty
          || [r.title(s), r.label(s), r.tool, r.task, r.thread].joined()
            .localizedCaseInsensitiveContains(search))
    }.sorted { d.pinned.contains($0.id) && !d.pinned.contains($1.id) }
  }
  var body: some View {
    VStack(alignment: .leading, spacing: 16) {
      if embeddedFocus {
        focus
      } else {
        HStack {
          Text(s.l("工作中心", "Work center")).font(.title2.bold())
          Spacer()
          Picker("", selection: $d.page) {
            Text(s.l("动态", "Threads")).tag(0)
            Text(s.l("待办与专注", "Focus")).tag(1)
            Text(s.l("用量", "Usage")).tag(2)
            Text(s.l("远程", "Remote")).tag(3)
          }.labelsHidden().pickerStyle(.segmented).frame(maxWidth: 368)
        }
        if d.page == 0 { board }
        if d.page == 1 { focus }
        if d.page == 2 { usage }
        if d.page == 3 { remote }
      }
    }.padding(24).tint(s.accent).onAppear { host.send(["op": "todo-list"]) }
  }
  func tile<V: View>(@ViewBuilder body: () -> V) -> some View {
    VStack(alignment: .leading, spacing: 10, content: body).frame(
      maxWidth: .infinity, alignment: .leading
    ).padding(15)
      .background(.background.opacity(0.80), in: RoundedRectangle(cornerRadius: 14))
      .overlay(RoundedRectangle(cornerRadius: 14).stroke(.primary.opacity(0.07)))
  }
  var board: some View {
    VStack(spacing: 14) {
      HStack(spacing: 12) {
        metric(1, "network", s.l("执行中", "Active"), d.rows.filter { $0.live && !$0.waiting }.count)
        metric(2, "hand.raised", s.l("等待处理", "Pending"), d.attention.count)
        metric(
          3, "flag", s.l("最近结束", "Recent"), d.rows.filter { !$0.live && !$0.thread.isEmpty }.count)
      }
      if !d.brief.isEmpty {
        HStack {
          Label(
            s.l("离开期间有 \(d.brief.count) 条新动态", "\(d.brief.count) new while away"),
            systemImage: "moon.stars.fill")
          Spacer()
          Button(s.l("查看未读", "Show unread")) { filter = 2 }
          Button(s.l("标记已读", "Mark read")) { host.acknowledge(d.brief) }
        }.padding(12).background(s.accent.opacity(0.12), in: RoundedRectangle(cornerRadius: 12))
      }
      HStack {
        Picker("", selection: $filter) {
          Text(s.l("全部", "All")).tag(0)
          Text(s.l("进行中", "Live")).tag(1)
          Text(s.l("未读", "Unread")).tag(2)
          Text(s.l("最近", "Recent")).tag(3)
          Text(s.l("远程", "Remote")).tag(4)
        }.labelsHidden().frame(width: 116)
        TextField(s.l("筛选任务、工具或主机", "Filter tasks, tools, hosts"), text: $search).textFieldStyle(
          .roundedBorder)
        Button(s.l("本页已读", "Mark read")) { host.acknowledge(content) }.disabled(
          !content.contains { $0.unread })
      }
      ScrollView {
        LazyVStack(spacing: 8) {
          if content.isEmpty {
            Image(systemName: "tray").font(.system(size: 31)).padding(.top, 40)
            Text(s.l("这里还没有动态", "No activity here")).bold()
            Text(s.l("仅显示实际收到的工作事件。", "Only confirmed events are shown.")).foregroundStyle(
              .secondary)
          }
          ForEach(content) { r in row(r) }
        }
      }
      Text(
        s.l(
          "仅保留本次启动后的本机记录。回合结束不代表目标已完成。",
          "Local history starts at launch. A turn ending does not prove a goal was met.")
      )
      .font(.caption).foregroundStyle(.secondary)
    }
  }
  func metric(_ index: Int, _ image: String, _ title: String, _ count: Int) -> some View {
    Button {
      filter = index
    } label: {
      HStack {
        Image(systemName: image).foregroundStyle(index == 2 && count > 0 ? Color.orange : s.accent)
        Text(title).foregroundStyle(.secondary)
        Spacer()
        Text("\(count)").font(.system(size: 23, weight: .medium, design: .rounded))
      }.padding(14).background(s.accent.opacity(0.08), in: RoundedRectangle(cornerRadius: 13))
    }.buttonStyle(.plain)
  }
  func row(_ r: WorkRow) -> some View {
    tile {
      HStack(spacing: 10) {
        Image(systemName: r.symbol).font(.title3).foregroundStyle(
          r.attention ? Color.orange : s.accent
        ).frame(width: 24)
        VStack(alignment: .leading, spacing: 5) {
          HStack {
            if r.unread { Circle().fill(s.accent).frame(width: 7, height: 7) }
            Text(r.task.isEmpty ? r.title(s) : r.task).bold().lineLimit(1)
            Text(r.label(s)).foregroundStyle(.secondary)
          }
          TimelineView(.periodic(from: .now, by: r.live ? 1 : 60)) { t in
            Text(
              (r.task.isEmpty ? "" : r.title(s) + "  ·  ")
                + r.detail(s, now: t.date.timeIntervalSince1970)
            )
            .font(.caption.monospacedDigit()).foregroundStyle(.secondary).lineLimit(1)
          }
        }
        Spacer()
        Button {
          if d.pinned.contains(r.id) { d.pinned.remove(r.id) } else { d.pinned.insert(r.id) }
        } label: {
          Image(systemName: d.pinned.contains(r.id) ? "pin.fill" : "pin")
        }.help(s.l("置顶", "Pin"))
        if r.unread {
          Button {
            host.acknowledge([r])
          } label: {
            Image(systemName: "checkmark.circle")
          }.help(s.l("已读", "Read"))
        }
        if r.host.isEmpty {
          Button {
            host.openStatistics(r.thread + "/" + r.turn)
          } label: {
            Image(systemName: "chart.bar")
          }.help(s.l("用量", "Usage"))
          Button {
            host.visit(r)
          } label: {
            Image(systemName: "arrow.up.forward.app")
          }.help(s.l("返回 Codex", "Open in Codex"))
        }
      }.buttonStyle(.borderless)
    }
  }
  var usage: some View {
    ScrollView {
      tile {
        HStack {
          Label(s.l("账户额度", "Account limits"), systemImage: "gauge.medium").font(.headline)
          Spacer()
          Button(s.l("读取额度", "Check limits")) { host.send(["op": "quota-read", "quiet": true]) }
        }
        Text(s.quota.isEmpty ? s.l("暂无额度快照", "No snapshot") : s.quota).textSelection(.enabled)
      }
      tile {
        HStack {
          Text(s.l("本机回合", "Local turns")).font(.headline)
          Spacer()
          Button(s.l("用量统计…", "Statistics…")) { host.openStatistics() }
        }
        if !s.usageChoices.isEmpty {
          Picker(
            "",
            selection: Binding(
              get: { s.usageSelected }, set: { host.send(["op": "usage", "selected": $0]) })
          ) {
            if s.usageSelected.isEmpty { Text(s.l("选择其他回合", "Choose another turn")).tag("") }
            ForEach(s.usageChoices, id: \.key) { Text($0.label).tag($0.key) }
          }.labelsHidden()
        }
        Text(s.usage.isEmpty ? s.l("暂无记录", "Not available") : s.usage).textSelection(.enabled)
      }
    }.onAppear { host.send(["op": "usage", "selected": s.usageSelected, "refresh": false]) }
      .onDisappear { host.send(["op": "usage-close"]) }
  }
  var focus: some View {
    ScrollView {
      VStack(alignment: .leading, spacing: 14) {
        tile {
          HStack {
            Text(s.l("专注一段时间", "Focus timer")).font(.headline)
            Spacer()
            if d.focus.active {
              Button(d.focus.paused ? s.l("继续", "Resume") : s.l("暂停", "Pause")) {
                host.adjustFocus()
              }
              Button(s.l("结束", "Stop")) { host.adjustFocus(cancel: true) }
            } else {
              ForEach([25, 45, 60], id: \.self) { n in Button("\(n)") { minutes = n } }
              Stepper("\(minutes) min", value: $minutes, in: 1...180).monospacedDigit()
              Button(s.l("开始", "Start")) { host.startFocus(minutes, task: task) }.buttonStyle(
                .borderedProminent)
            }
          }
          if d.focus.active {
            Text(d.focus.clock).font(.system(size: 46, weight: .medium, design: .rounded))
              .monospacedDigit()
            ProgressView(value: d.focus.duration - d.focus.remaining, total: d.focus.duration)
            if let linked = s.tasks.first(where: { $0.id == d.focus.task }) { Text(linked.text) }
          } else {
            Picker(s.l("关联待办", "To-do"), selection: $task) {
              Text(s.l("只计时", "Timer only")).tag("")
              ForEach(s.tasks.filter { !$0.done }) { t in Text(t.text).tag(t.id) }
            }
          }
          Text(
            s.l("专注时暂停闲聊，锁屏或开会时暂停计时。", "Pauses small talk. Locking or meeting pauses the clock.")
          ).font(.caption).foregroundStyle(.secondary)
        }
        tile {
          HStack {
            Label(s.l("会议模式", "Meeting mode"), systemImage: "video.slash")
            Spacer()
            if d.meeting {
              Button(s.l("结束会议", "End meeting")) { host.endMeeting() }
            } else {
              ForEach([30, 60, 120], id: \.self) { n in Button("\(n) min") { host.beginMeeting(n) }
              }
              Button(s.l("手动结束", "Until stopped")) { host.beginMeeting(0) }
            }
          }
          Text(
            s.l(
              "隐藏桌宠，静音所有播报。点击菜单栏图标或使用唤醒快捷键恢复。",
              "Hides the pet and mutes alerts. Resume from the menu bar or with the wake shortcut.")
          ).font(.caption).foregroundStyle(.secondary)
        }
        tile {
          Text(s.l("待办", "To-dos")).font(.headline)
          HStack {
            TextField(s.l("下一件小事", "Next up"), text: $todo).onSubmit(add)
            Toggle(s.l("提醒", "Remind"), isOn: $timed)
            Button(s.l("添加", "Add"), action: add).disabled(
              todo.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
          }
          if timed { DatePicker(s.l("时间", "When"), selection: $due) }
          ForEach(s.tasks) { t in
            HStack {
              Button {
                host.send(["op": "todo-toggle", "id": t.id])
              } label: {
                Image(systemName: t.done ? "checkmark.circle.fill" : "circle")
              }
              Text(t.text).strikethrough(t.done)
              Spacer()
              if let due = t.due {
                Text(Date(timeIntervalSince1970: due), style: .relative).font(.caption)
              }
              if !t.done && !d.focus.active { Button(s.l("关联", "Link")) { task = t.id } }
              Button {
                host.send(["op": "todo-delete", "id": t.id])
                if task == t.id { task = "" }
              } label: {
                Image(systemName: "trash")
              }
            }.buttonStyle(.borderless)
          }
        }
      }
    }
  }
  func add() {
    let word = todo.trimmingCharacters(in: .whitespacesAndNewlines)
    guard !word.isEmpty else { return }
    var op: [String: Any] = ["op": "todo-add", "text": word]
    if timed { op["due"] = ISO8601DateFormatter().string(from: due) }
    host.send(op)
    todo = ""
  }
  func saveHosts(_ list: [String]) {
    if d.allow(list) {
      host.sendConfig()
      hostName = ""
      warn = ""
    } else {
      warn = s.l("未保存，请检查主机名和文件权限。", "Could not save. Check host name and permissions.")
    }
  }
  var remote: some View {
    ScrollView {
      tile {
        Label(s.l("已授权的 SSH 主机", "Authorized SSH hosts"), systemImage: "server.rack").font(
          .headline)
        Text(
          s.l(
            "仅查询远程 Codex 根回合的 ID、时间和状态，每 30 秒一次。使用已有 SSH 别名和主机密钥，远端需有 Python 3。不会安装服务、回传内容或执行项目命令。",
            "Polls root Codex turn IDs, times and state every 30 seconds using an existing SSH alias and trusted host key. Python 3 required. No service, prompts or project commands."
          )
        ).foregroundStyle(.secondary)
        ForEach(d.remotes, id: \.self) { name in
          HStack {
            Text(name).bold()
            if let r = d.rows.first(where: { $0.host == name }) {
              Text(r.label(s)).foregroundStyle(.secondary)
            }
            Spacer()
            Button(s.l("撤销", "Revoke")) { saveHosts(d.remotes.filter { $0 != name }) }
          }
        }
        HStack {
          TextField(s.l("本机 SSH 别名", "Local SSH alias"), text: $hostName)
          Button(s.l("授权只读访问…", "Authorize…")) { confirm = true }
            .disabled(
              s.profile != "main" || d.remotes.count >= 6 || !WorkDesk.validHost(hostName)
                || d.remotes.contains(hostName))
        }
        if !warn.isEmpty { Text(warn).foregroundStyle(.orange) }
        Text(
          s.l(
            "授权仅对本机主窗口有效，最多六台。撤销后不再轮询，已发起的查询结果会丢弃。",
            "Local main profile only. Up to six hosts. Revoking drops pending results.")
        ).font(.caption)
      }
    }.alert(s.l("允许读取 ", "Read status from ") + hostName + "?", isPresented: $confirm) {
      Button(s.l("取消", "Cancel"), role: .cancel) {}
      Button(s.l("允许", "Allow")) { saveHosts(d.remotes + [hostName]) }
    } message: {
      Text(
        s.l(
          "将通过 SSH 发送并运行固定的只读 Python 脚本。请确认这是你信任的主机。",
          "A fixed, read-only Python script will run via SSH. Only authorize a trusted host."))
    }
  }
}
