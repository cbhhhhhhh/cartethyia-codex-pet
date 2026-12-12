import AppKit
import Combine
import SwiftUI

private func shortened(_ n: Int) -> String {
  for (base, suffix) in [(1_000_000_000, "B"), (1_000_000, "M"), (1000, "K")] where n >= base {
    return String(format: n >= base * 100 ? "%.0f" : "%.1f", Double(n) / Double(base)) + suffix
  }
  return String(n)
}

struct TaskTicket: Decodable {
  let task: String
  let tokens: Int
  let fresh, output, hit: Int?
  let cost: Double?
  let partial: Bool
  func title(_ s: CompanionState) -> String {
    var text = (partial ? s.l("已记录 ", "Observed ") : "") + shortened(tokens) + " tokens"
    if let cost {
      text += "  ·  ≈" + String(format: "$%.3f", cost)
    } else if let fresh, let hit, fresh + hit > 0 {
      text +=
        "  ·  " + s.l("命中 ", "Hit ")
        + String(format: "%.1f%%", 100 * Double(hit) / Double(fresh + hit))
    }
    return text
  }
  func details(_ s: CompanionState) -> String {
    let a = [fresh, output, hit].map { $0?.formatted() ?? "—" }
    return s.l(
      "新增输入 \(a[0]) · 输出 \(a[1]) · 缓存 \(a[2])", "New \(a[0]) · Out \(a[1]) · Cached \(a[2])")
  }
}

extension Host {
  func acceptTicket(_ message: [String: Any]) {
    guard s.config.receiptOn != false, let v = message["receipt"] as? [String: Any],
      let raw = try? JSONSerialization.data(withJSONObject: v),
      let t = try? JSONDecoder().decode(TaskTicket.self, from: raw)
    else { return }
    if receipts.count >= 24, let key = receipts.keys.first { receipts.removeValue(forKey: key) }
    receipts[t.task] = t
    if message["type"] as? String == "receipt", let n = shownNotice,
      n.thread + "/" + n.turn == t.task, card.target == n.thread,
      card.mode == .speech, bubble?.isVisible == true
    {
      card.ticket = t
      surface(.speech)
    }
  }
  func openStatistics(_ task: String = "") {
    stats.filter = MetricQuery(days: task.isEmpty ? 7 : 90, task: task)
    s.settingsTab = "用量统计"
    settings()
  }
}

struct MetricQuery: Equatable {
  var days = 7
  var task = "", view = "requests", app = "", provider = "", model = "", code = ""
  var page = 0
  var from = Date().addingTimeInterval(-6 * 86400), to = Date()
  func arguments() -> [String: Any] {
    let f = DateFormatter()
    f.locale = Locale(identifier: "en_US_POSIX")
    f.dateFormat = "yyyy-MM-dd"
    f.calendar = Calendar(identifier: .gregorian)
    let a =
      days == 0
      ? from : Calendar.current.date(byAdding: .day, value: 1 - days, to: Date()) ?? Date()
    return [
      "from": f.string(from: a), "to": f.string(from: days == 0 ? to : Date()), "task": task,
      "view": view,
      "app": app, "provider": provider, "model": model, "code": code, "page": page,
    ]
  }
}
struct Metric: Decodable {
  let requests, priced, tokens, input, output, hit, reasoning, uncached, sub: Int
  let reported, inputKnown, outputKnown, hitKnown, uncachedKnown, reasoningKnown: Int
  let cacheBase, cacheInput: Int
  let usd: Double
  let key, app, provider, model, task, role: String?
  let at: Double?
  let code, duration, first: Int?
  var ratio: Double? { cacheBase == 0 ? nil : 100 * Double(cacheInput) / Double(cacheBase) }
  func level(_ idx: Int) -> Double? {
    switch idx {
    case 0: return priced > 0 ? usd : nil
    case 1: return Double(requests)
    case 2: return reported > 0 ? Double(tokens) : nil
    default: return ratio
    }
  }
  var cost: String {
    priced == 0
      ? "—"
      : String(format: usd > 0 && usd < 0.01 ? "$%.5f" : usd < 1 ? "$%.3f" : "$%.2f", usd)
        + (priced < requests ? "*" : "")
  }
  var cache: String { ratio.map { String(format: "%.1f%%", $0) } ?? "—" }
  var speed: String {
    guard let duration, duration > 0, outputKnown > 0, output > 0 else { return "—" }
    return String(format: "%.1f", Double(output) * 1000 / Double(duration))
  }
  func display(_ idx: Int) -> String {
    [
      cost, requests.formatted(),
      reported > 0 ? shortened(tokens) + (reported < requests ? "*" : "") : "—", cache,
    ][idx]
  }
  func printCount(_ n: Int, _ k: Int) -> String {
    k == 0 ? "—" : n.formatted() + (k < requests ? "*" : "")
  }
}
struct Report: Decodable {
  let summary: Metric
  let daily, rows: [Metric]
  let options: [String: [String]]
  let entries, issues: Int
  let asOf: Double
  let custom: [Double]?
}

final class StatisticsCenter: ObservableObject {
  @Published var report: Report?
  @Published var filter = MetricQuery()
  @Published var busy = false
  @Published var failure = false
  private var serial = 0
  private var pending: DispatchWorkItem?
  func refresh(_ host: Host, price: [String: Any]? = nil) {
    serial += 1
    let id = serial
    var request = filter.arguments()
    if let price { request["price"] = price }
    guard let raw = try? JSONSerialization.data(withJSONObject: request) else { return }
    pending?.cancel()
    busy = true
    failure = false
    let item = DispatchWorkItem { [weak host, weak self] in
      guard let self, let host, self.serial == id else { return }
      host.runResource("metrics.py", [String(decoding: raw, as: UTF8.self)]) {
        [weak self] ok, json in
        guard let self, self.serial == id else { return }
        self.busy = false
        guard ok, let r = try? JSONDecoder().decode(Report.self, from: Data(json.utf8)) else {
          self.failure = true
          self.report = nil
          return
        }
        self.report = r
      }
    }
    pending = item
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.12, execute: item)
  }
}
struct StatisticsView: View {
  @ObservedObject var s: CompanionState
  @ObservedObject var center: StatisticsCenter
  let host: Host
  @CPPState var selection = 2
  @CPPState var hovered = ""
  @CPPState var expand = true
  @CPPState var price = false
  @CPPState var rates = ["", "", ""]
  @CPPState var extra = false
  @CPPState var info = false
  let tick = Timer.publish(every: 35, on: .main, in: .common).autoconnect()
  var names: [String] {
    s.useEnglish
      ? ["Est. USD", "Requests", "Tokens", "Cache hit"] : ["估算费用", "请求数", "消耗 Tokens", "缓存命中率"]
  }
  var q: MetricQuery { center.filter }
  func bind<T>(_ path: WritableKeyPath<MetricQuery, T>) -> Binding<T> {
    Binding(
      get: { center.filter[keyPath: path] },
      set: { v in
        var x = q
        x[keyPath: path] = v
        x.page = 0
        center.filter = x
      })
  }
  var body: some View {
    VStack(alignment: .leading, spacing: 11) {
      header
      controls
      if center.failure {
        Text(
          s.l(
            "无法读取本机用量，请检查记录及日期范围（最长 93 天）。",
            "Cannot read local usage. Check dates and files (93 days max).")
        ).foregroundStyle(.secondary)
      }
      if let r = center.report {
        totals(r.summary)
        if expand && q.task.isEmpty { trend(r) }
        data(r)
        footer(r)
      } else if center.busy {
        Spacer()
        HStack {
          Spacer()
          ProgressView(s.l("正在建立本机用量索引…", "Indexing local usage…"))
          Spacer()
        }
      }
      Spacer(minLength: 0)
    }.padding(16).onAppear { center.refresh(host) }
      .onChange(of: q) { _, _ in
        hovered = ""
        center.refresh(host)
      }
      .onReceive(tick) { _ in
        if host.mainWindow?.occlusionState.contains(.visible) == true, host.nav.page == .settings,
          s.settingsTab == "用量统计", !center.busy, !host.privacy, !price
        {
          center.refresh(host)
        }
      }.sheet(isPresented: $price) { priceEditor }
  }
  var header: some View {
    HStack {
      Label(s.l("用量统计", "Usage"), systemImage: "chart.bar.xaxis").font(.title3.bold())
      Button {
        info = true
      } label: {
        Image(systemName: "questionmark.circle")
      }.buttonStyle(.plain).popover(isPresented: $info) {
        VStack(alignment: .leading, spacing: 10) {
          Text(s.l("仅本机统计", "On this Mac")).font(.headline)
          Text(
            s.l(
              "Codex 每条有效且累计量有变化的用量记录计一次。桌宠按每次模型调用计数，重试单独计算。按本机日期汇总，未记录的请求无法补推。",
              "One changing Codex token sample or companion model call per request. Retries count separately. Days use local time. Unlogged calls are unavailable."
            ))
          Text(
            s.l(
              "输入包含缓存命中，新增输入已扣除命中。推理包含在输出中。命中率按有记录的命中量除以对应总输入。速度是整次调用的平均输出速度。",
              "Input includes cache hits. New input excludes hits. Output includes reasoning. Cache hit uses matching input counts. Speed is average output per second over the whole call."
            ))
          Text(
            s.l(
              "费用按内置或自定 API 单价估算，不能代表订阅账单。星号表示只有部分请求有记录，横线表示未提供。",
              "API estimates use bundled or custom rates. Actual subscription billing may differ. * marks partial coverage and — missing data."
            ))
          Text(
            s.l(
              "只合并可确认归属的子任务。不向服务器同步用量。",
              "Only linked child turns are included in a task. Usage stays local."))
        }.padding(17).frame(width: 345)
      }
      if !q.task.isEmpty {
        Button(s.l("此任务 ", "Task ") + q.task.suffix(6) + " ×") { center.filter = MetricQuery() }
      }
      Spacer()
      if center.busy { ProgressView().controlSize(.small) }
      if let at = center.report?.asOf {
        Text(Date(timeIntervalSince1970: at), style: .time).font(.caption).foregroundStyle(
          .secondary)
      }
      Button {
        center.refresh(host)
      } label: {
        Image(systemName: "arrow.clockwise")
      }.disabled(center.busy)
      Button {
        expand.toggle()
      } label: {
        Image(systemName: expand ? "chevron.up" : "chevron.down")
      }.help(s.l("展开或收起趋势图", "Toggle chart"))
    }
  }
  var controls: some View {
    VStack(spacing: 6) {
      HStack(spacing: 7) {
        Picker("", selection: bind(\.days)) {
          ForEach([1, 7, 30, 90], id: \.self) { n in
            Text(n == 1 ? s.l("今天", "Today") : s.l("近 \(n) 天", "Last \(n) days")).tag(n)
          }
          Text(s.l("自定义", "Custom")).tag(0)
        }.frame(width: 105)
        filter("app", s.l("应用", "App"), \.app)
        filter("provider", s.l("供应商", "Provider"), \.provider)
        filter("model", s.l("模型", "Model"), \.model)
        filter("code", s.l("状态码", "HTTP"), \.code).frame(maxWidth: 100)
        Button {
          center.filter = MetricQuery()
        } label: {
          Image(systemName: "line.3.horizontal.decrease")
        }.help(s.l("重置筛选", "Clear filters"))
      }.labelsHidden().controlSize(.small)
      if q.days == 0 {
        HStack {
          DatePicker(s.l("开始", "From"), selection: bind(\.from), displayedComponents: .date)
          DatePicker(s.l("截至", "To"), selection: bind(\.to), displayedComponents: .date)
          Spacer()
        }
      }
    }
  }
  func filter(_ key: String, _ title: String, _ path: WritableKeyPath<MetricQuery, String>)
    -> some View
  {
    let options = center.report?.options[key] ?? []
    let val = q[keyPath: path]
    return Picker(title, selection: bind(path)) {
      Text(title).tag("")
      ForEach(options, id: \.self) { Text($0).tag($0) }
      if !val.isEmpty && !options.contains(val) { Text(val).tag(val) }
    }.help(val.isEmpty ? title : val)
  }
  func totals(_ g: Metric) -> some View {
    VStack(spacing: 8) {
      HStack(spacing: 8) {
        ForEach(0..<4, id: \.self) { idx in
          Button {
            selection = idx
            expand = true
          } label: {
            VStack(alignment: .leading, spacing: 6) {
              Text(names[idx]).foregroundStyle(.secondary).font(.callout)
              Text(g.display(idx)).font(.system(size: 22, weight: .semibold, design: .rounded))
                .monospacedDigit().lineLimit(1).minimumScaleFactor(0.6)
            }.frame(maxWidth: .infinity, alignment: .leading).padding(12)
              .background(
                s.accent.opacity(selection == idx ? 0.16 : 0.045),
                in: RoundedRectangle(cornerRadius: 12))
          }.buttonStyle(.plain)
        }
      }
      HStack(spacing: 14) {
        pair(s.l("输入", "In"), g.printCount(g.input, g.inputKnown))
        pair(s.l("新增", "New"), g.printCount(g.uncached, g.uncachedKnown))
        pair(s.l("命中", "Hits"), g.printCount(g.hit, g.hitKnown))
        pair(s.l("输出", "Out"), g.printCount(g.output, g.outputKnown))
        pair(s.l("推理", "Reasoning"), g.printCount(g.reasoning, g.reasoningKnown))
        Spacer(minLength: 0)
      }.font(.caption).monospacedDigit().lineLimit(1).minimumScaleFactor(0.7).textSelection(
        .enabled)
    }
  }
  func pair(_ name: String, _ value: String) -> some View {
    HStack(spacing: 3) {
      Text(name).foregroundStyle(.secondary)
      Text(value).bold()
    }
  }
  func trend(_ r: Report) -> some View {
    let largest = max(0.000001, r.daily.compactMap { $0.level(selection) }.max() ?? 1)
    let sample = r.daily.first { $0.key == hovered }
    return VStack(spacing: 5) {
      HStack {
        Text(names[selection] + s.l(" · 按天", " · Daily")).bold()
        Spacer()
        if let m = sample {
          Text(
            (m.key ?? "") + "     "
              + (selection == 2 ? m.printCount(m.tokens, m.reported) : m.display(selection))
          ).monospacedDigit()
        } else {
          Text(s.l("点击柱形查看当天", "Select a bar for a day")).foregroundStyle(.secondary)
        }
      }.font(.caption)
      HStack(alignment: .bottom, spacing: r.daily.count > 30 ? 1 : 4) {
        ForEach(r.daily, id: \.key) { m in
          let fraction = (m.level(selection) ?? 0) / largest
          Button {
            if let str = m.key, let dt = day(str) {
              var x = q
              x.days = 0
              x.from = dt
              x.to = dt
              x.page = 0
              center.filter = x
            }
          } label: {
            VStack(spacing: 0) {
              Spacer(minLength: 0)
              if r.daily.count <= 7 && fraction > 0 {
                Text(m.display(selection)).font(.system(size: 10, design: .rounded))
                  .foregroundStyle(s.accent).lineLimit(1).padding(.bottom, 3)
              }
              RoundedRectangle(cornerRadius: 3).fill(s.accent.opacity(hovered == m.key ? 1 : 0.76))
                .frame(maxWidth: 44).frame(
                  height: fraction > 0 ? max(2, (r.daily.count <= 7 ? 57 : 74) * fraction) : 0)
            }.frame(maxWidth: .infinity).contentShape(Rectangle())
          }.buttonStyle(.plain).onHover { on in hovered = on ? m.key ?? "" : "" }
            .accessibilityLabel((m.key ?? "") + " " + m.display(selection))
        }
      }.frame(height: 76)
      Divider()
      HStack {
        if r.daily.count <= 7 {
          ForEach(r.daily, id: \.key) { m in
            Text(String((m.key ?? "").suffix(5))).frame(maxWidth: .infinity)
          }
        } else {
          Text(r.daily.first?.key ?? "")
          Spacer()
          Text(r.daily.last?.key ?? "")
        }
      }.font(.caption2).foregroundStyle(.secondary)
    }.padding(11).background(.background.opacity(0.65), in: RoundedRectangle(cornerRadius: 12))
  }
  func day(_ str: String) -> Date? {
    let f = DateFormatter()
    f.locale = Locale(identifier: "en_US_POSIX")
    f.dateFormat = "yyyy-MM-dd"
    return f.date(from: str)
  }

  func data(_ r: Report) -> some View {
    VStack(alignment: .leading, spacing: 8) {
      HStack(spacing: 10) {
        Picker("", selection: bind(\.view)) {
          Text(s.l("请求", "Requests")).tag("requests")
          Text(s.l("任务", "Tasks")).tag("task")
          Text(s.l("每日", "Daily")).tag("day")
          Text(s.l("供应商", "Providers")).tag("provider")
          Text(s.l("模型", "Models")).tag("model")
        }.labelsHidden().pickerStyle(.segmented).frame(maxWidth: 430)
        Spacer()
        Text("\(r.entries)").foregroundStyle(.secondary)
        Button {
          extra.toggle()
        } label: {
          Image(systemName: "rectangle.split.3x1")
        }.help(s.l("更多列", "More columns"))
        if r.entries > 40 {
          Button {
            center.filter.page -= 1
          } label: {
            Image(systemName: "chevron.left")
          }.disabled(q.page == 0)
          Text("\(q.page+1)/\((r.entries+39)/40)")
          Button {
            center.filter.page += 1
          } label: {
            Image(systemName: "chevron.right")
          }.disabled((q.page + 1) * 40 >= r.entries)
        }
      }.controlSize(.small)
      if r.rows.isEmpty {
        Text(s.l("当前范围内没有可确认的请求记录", "No verified requests in this range")).padding(24)
          .foregroundStyle(.secondary)
        Spacer()
      } else {
        ScrollView([.horizontal, .vertical]) {
          LazyVStack(alignment: .leading, spacing: 0, pinnedViews: .sectionHeaders) {
            Section {
              ForEach(Array(r.rows.enumerated()), id: \.offset) { idx, m in
                Button {
                  drill(m)
                } label: {
                  fields(m).background(idx % 2 == 0 ? .clear : s.accent.opacity(0.04)).contentShape(
                    Rectangle())
                }.buttonStyle(.plain).help(hint(m))
              }
            } header: {
              fields(nil).foregroundStyle(.secondary).background(
                Color(nsColor: .windowBackgroundColor))
            }
          }
        }.id("\(q.view)-\(q.page)")
      }
    }
  }
  func hint(_ m: Metric) -> String {
    var parts = [m.model, m.provider, m.key, m.task].compactMap { $0 }.filter { !$0.isEmpty }
    if m.sub > 0 { parts.append(s.l("含子任务请求 ", "Child requests ") + String(m.sub)) }
    if m.role == "child" { parts.append(s.l("子任务", "Child task")) }
    return parts.joined(separator: "\n")
  }
  func drill(_ m: Metric) {
    var x = q
    if q.view == "provider" {
      x.provider = m.key ?? ""
    } else if q.view == "model" {
      x.model = m.key ?? ""
    } else if q.view == "day", let dt = day(m.key ?? "") {
      x.days = 0
      x.from = dt
      x.to = dt
    } else if let task = m.task, !task.isEmpty {
      x.task = task
    } else {
      return
    }
    x.page = 0
    x.view = "requests"
    center.filter = x
  }
  func cell(_ text: String, _ width: CGFloat, _ leading: Bool = false) -> some View {
    Text(text).lineLimit(1).truncationMode(.middle).frame(
      width: width, alignment: leading ? .leading : .trailing)
  }
  func fields(_ m: Metric?) -> some View {
    let req = q.view == "requests"
    let when = m?.at.map {
      Date(timeIntervalSince1970: $0).formatted(date: .omitted, time: .standard)
    }
    return HStack(spacing: 7) {
      if req {
        cell(when ?? s.l("时间", "Time"), 73, true)
        cell(m?.app ?? s.l("应用", "App"), 53, true)
        cell(m?.provider ?? s.l("供应商", "Provider"), 72, true)
        cell(m?.model ?? s.l("模型", "Model"), 111, true)
      } else {
        cell(m?.key ?? s.l("分组", "Group"), 151, true)
        cell(m?.requests.formatted() ?? s.l("请求", "Calls"), 55)
        cell(m?.cache ?? s.l("命中率", "Hit %"), 59)
        cell(m?.printCount(m?.tokens ?? 0, m?.reported ?? 0) ?? "Tokens", 90)
      }
      cell(m?.cost ?? s.l("估算", "Est."), 67)
      cell(m?.printCount(m?.uncached ?? 0, m?.uncachedKnown ?? 0) ?? s.l("新增输入", "New input"), 77)
      cell(m?.printCount(m?.output ?? 0, m?.outputKnown ?? 0) ?? s.l("输出", "Output"), 62)
      cell(m?.printCount(m?.hit ?? 0, m?.hitKnown ?? 0) ?? s.l("缓存命中", "Cached"), 83)
      if extra {
        cell(m?.printCount(m?.input ?? 0, m?.inputKnown ?? 0) ?? s.l("总输入", "Input"), 86)
        cell(m?.printCount(m?.reasoning ?? 0, m?.reasoningKnown ?? 0) ?? s.l("推理", "Reason"), 62)
        if req {
          cell(m?.printCount(m?.tokens ?? 0, m?.reported ?? 0) ?? "Tokens", 82)
          cell(m?.speed ?? "tok/s", 53)
          cell(m == nil ? "HTTP" : m?.code?.formatted() ?? "—", 48)
          cell(m == nil ? s.l("耗时 ms", "Total ms") : m?.duration?.formatted() ?? "—", 70)
          cell(m == nil ? s.l("首字 ms", "First ms") : m?.first?.formatted() ?? "—", 70)
        }
      }
    }.font(.system(size: 11.5, weight: m == nil ? .semibold : .regular)).monospacedDigit().padding(
      .horizontal, 4
    ).frame(height: 27)
  }
  func footer(_ r: Report) -> some View {
    VStack(alignment: .leading, spacing: 5) {
      HStack {
        let n = r.summary.requests - r.summary.priced
        Text(
          s.l(
            "API 等价估算 · \(n) 次未定价 · 子任务 \(r.summary.sub) 次",
            "API estimate · \(n) unpriced · \(r.summary.sub) child requests")
        ).foregroundStyle(.secondary)
        if r.issues > 0 {
          Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(.orange).help(
            s.l("部分记录不完整", "Some logs have gaps"))
        }
        Spacer()
        Button(s.l("自定单价…", "Rates…")) {
          rates = r.custom?.map { String($0) } ?? ["", "", ""]
          price = true
        }.help(s.l("选择供应商和模型后，可自定义单价", "Filter to one provider and model first")).disabled(
          q.provider.isEmpty || q.model.isEmpty || center.busy)
        Toggle(
          s.l("结束时附用量", "Show on finish"),
          isOn: Binding(get: { s.config.receiptOn != false }, set: { s.config.receiptOn = $0 })
        ).toggleStyle(.switch)
      }.controlSize(.small)
    }.font(.caption)
  }
  var priceEditor: some View {
    VStack(alignment: .leading, spacing: 14) {
      Text(q.provider + " · " + q.model).font(.headline)
      Text(
        s.l(
          "美元 / 百万 Tokens，仅覆盖这组供应商与模型在统计页面的估算。",
          "USD per million tokens. Overrides this provider and model on this dashboard only."))
      ForEach(0..<3, id: \.self) { i in
        HStack {
          Text(
            (s.useEnglish ? ["New input", "Cached input", "Output"] : ["新增输入", "缓存读取", "输出"])[i]
          ).frame(width: 105, alignment: .leading)
          TextField("USD", text: $rates[i])
        }
      }
      HStack {
        Button(s.l("恢复默认", "Reset")) {
          center.refresh(host, price: ["remove": true])
          price = false
        }
        Spacer()
        Button(s.l("取消", "Cancel")) { price = false }
        Button(s.l("保存", "Save")) {
          center.refresh(host, price: ["input": rates[0], "hit": rates[1], "output": rates[2]])
          price = false
        }.disabled(!rates.allSatisfy { Double($0).map { (0...1_000_000).contains($0) } ?? false })
      }
    }.padding(24).frame(width: 420)
  }
}
