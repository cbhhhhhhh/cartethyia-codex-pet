import AppKit
import SwiftUI

enum Destination: Int, CaseIterable {
  case home, library, shows, art, history, journal, work, focus, service, settings
  var symbol: String {
    [
      "house", "person.2", "play.square.stack", "photo.on.rectangle.angled",
      "bubble.left.and.bubble.right", "book.closed", "tray.full", "timer", "externaldrive",
      "gearshape",
    ][rawValue]
  }
  func title(_ s: CompanionState) -> String {
    let names =
      s.useEnglish
      ? [
        "Home", "Characters", "Motion atlas", "Illustrations", "Chat history", "Journal",
        "Work center", "To-dos & focus", "Data & updates", "Settings",
      ] : ["首页", "角色库", "动作图鉴", "插画收藏", "聊天记录", "陪伴日记", "工作中心", "待办与专注", "数据与更新", "设置"]
    return names[rawValue]
  }
}

struct Take: Identifiable, Decodable {
  let id, title, group, poster: String
  let system: Bool
  static func list(_ role: String) -> [Self] {
    let url = petDirectory(role).appendingPathComponent("repertoire.json")
    guard let data = try? Data(contentsOf: url) else { return [] }
    return (try? JSONDecoder().decode([Self].self, from: data)) ?? []
  }
}

final class Navigation: ObservableObject {
  @Published var page: Destination = .home
  @Published var journalTab = 0
  @Published var takes = [Take]()
  @Published var selected = ""
  var stamp = ""
  func refresh(_ s: CompanionState) {
    let key = s.config.pack + ":" + String(s.libraryRevision)
    if stamp != key {
      stamp = key
      takes = Take.list(s.config.pack)
      selected = ""
    }
  }
}

extension Host: NSWindowDelegate {
  func mainPage(_ destination: Destination, tab: Int = 0) {
    nav.refresh(s)
    nav.journalTab = tab
    nav.page = destination
    if destination == .work { desk.page = 0 }
    if mainWindow == nil {
      let view = PetHome(s: s, nav: nav, host: self)
      let w = window("Codex Pet Plus", view)
      w.styleMask.formUnion([.miniaturizable, .fullSizeContentView])
      w.titleVisibility = .hidden
      w.titlebarAppearsTransparent = true
      w.delegate = self
      w.isMovableByWindowBackground = true
      w.setContentSize(NSSize(width: 1040, height: 722))
      w.center()
      w.setFrameAutosaveName("CodexPetPlus.Main.070")
      mainWindow = w
    }
    present(mainWindow)
  }
  func windowWillClose(_ note: Notification) {
    if let w = note.object as? NSWindow, w === mainWindow {
      mainWindow = nil
      w.contentViewController = nil
      if card.mode != .usage { send(["op": "usage-close"]) }
    }
  }
  @objc func home() { mainPage(.home) }
  func playFromBook(_ title: String) {
    guard !privacy, !sleeping, !leased else { return }
    if !overlay.isVisible && s.config.placement == "off" { toggle() }
    if performClip(title, speak: true) { noticeTouch(title) }
  }
}

struct PetHome: View {
  @ObservedObject var s: CompanionState
  @ObservedObject var nav: Navigation
  let host: Host
  var body: some View {
    HStack(spacing: 0) {
      sidebar.frame(width: 194).background(.thinMaterial)
      Divider()
      ZStack {
        Color(nsColor: .windowBackgroundColor)
        LinearGradient(
          colors: [s.paper.opacity(0.11), .clear], startPoint: .top, endPoint: .bottom)
        content.id(s.config.pack + "." + String(nav.page.rawValue)).frame(
          maxWidth: .infinity, maxHeight: .infinity)
      }
    }.frame(minWidth: 962, idealWidth: 1040, minHeight: 665, idealHeight: 722)
      .tint(s.accent).ignoresSafeArea(.container, edges: .top)
      .onChange(of: s.config.pack) { _, _ in nav.refresh(s) }
      .onChange(of: s.libraryRevision) { _, _ in nav.refresh(s) }
  }
  var sidebar: some View {
    VStack(alignment: .leading, spacing: 3) {
      HStack(spacing: 6) {
        Image(nsImage: NSApp.applicationIconImage).resizable().frame(width: 40, height: 40)
        Text("Codex Pet Plus").font(.system(size: 15, weight: .bold, design: .rounded))
      }.padding(.bottom, 17)
      links([.home, .library, .shows, .art])
      Divider().padding(.vertical, 10).padding(.horizontal, 8)
      links([.history, .journal, .work, .focus])
      Spacer(minLength: 10)
      links([.service, .settings])
      Divider().padding(.vertical, 8).padding(.horizontal, 8)
      HStack(spacing: 2) {
        Text("v0.7.0").font(.system(size: 11, design: .rounded)).foregroundStyle(.secondary)
        Spacer()
        Button {
          s.config.interfaceLanguage = s.useEnglish ? "zh" : "en"
        } label: {
          Label(s.useEnglish ? "中文" : "English", systemImage: "globe").font(.caption)
        }.buttonStyle(.borderless)
      }.padding(.horizontal, 10)
    }.padding(.top, 44).padding(.horizontal, 12).padding(.bottom, 20)
  }
  func links(_ items: [Destination]) -> some View {
    ForEach(items, id: \.rawValue) { item in
      let on = nav.page == item
      Button {
        if item == .service { host.manager.refresh() }
        if item == .library { host.libraryControls.selected = s.config.pack }
        if item == .work { host.desk.page = 0 }
        nav.journalTab = 0
        nav.page = item
      } label: {
        HStack(spacing: 11) {
          Image(systemName: item.symbol).symbolVariant(on ? .fill : .none).font(
            .system(size: 15, weight: .medium)
          ).frame(width: 20)
          Text(item.title(s)).font(.system(size: 14, weight: on ? .semibold : .regular))
          Spacer()
          if item == .work { PendingCount(d: host.desk) }
        }.foregroundStyle(on ? s.accent : Color.primary.opacity(0.79))
          .padding(.horizontal, 12).frame(height: 38)
          .background(
            on ? s.accent.opacity(0.14) : Color.clear, in: RoundedRectangle(cornerRadius: 10)
          )
          .contentShape(Rectangle())
      }.buttonStyle(.plain).accessibilityAddTraits(on ? .isSelected : [])
    }
  }
  @ViewBuilder var content: some View {
    switch nav.page {
    case .home: PortraitHome(s: s, j: s.journal, nav: nav, host: host)
    case .library: CharacterLibrary(state: s, host: host, controls: host.libraryControls)
    case .shows: CollectionView(s: s, j: s.journal, nav: nav, host: host, art: false)
    case .art: CollectionView(s: s, j: s.journal, nav: nav, host: host, art: true)
    case .history: ChatView(state: s, host: host, edits: host.historyEdits).padding(12)
    case .journal:
      JournalPage(state: s, journal: s.journal, host: host, selection: nav.journalTab).id(
        nav.journalTab
      ).padding(26)
    case .work: WorkView(s: s, d: host.desk, host: host)
    case .focus: WorkView(s: s, d: host.desk, host: host, embeddedFocus: true)
    case .settings: Settings(state: s, host: host)
    case .service: ServicePanel(state: s, manager: host.manager).padding(6)
    }
  }
}
struct PendingCount: View {
  @ObservedObject var d: WorkDesk
  var body: some View {
    if !d.attention.isEmpty {
      Text("\(d.attention.count)").font(.caption.bold()).foregroundStyle(.white).padding(
        .horizontal, 6
      ).padding(.vertical, 2).background(.orange, in: Capsule())
    }
  }
}

struct Orbits: View {
  let accent: Color
  var body: some View {
    Canvas { context, size in
      let w = size.width
      let h = size.height
      for i in 0..<5 {
        let r = CGFloat(i) * 13 + 132
        let rect = CGRect(x: w * 0.76 - r, y: h * 0.63 - r, width: r * 2, height: r * 2)
        context.stroke(
          Path(ellipseIn: rect), with: .color(accent.opacity(i == 0 ? 0.28 : 0.13)), lineWidth: 1)
      }
      for i in 0...2 {
        var wave = Path()
        wave.move(to: CGPoint(x: -4, y: h * (0.74 + Double(i) * 0.06)))
        wave.addCurve(
          to: CGPoint(x: w + 8, y: h * 0.77 - Double(i) * 40),
          control1: CGPoint(x: w * 0.32, y: h * 1.34),
          control2: CGPoint(x: w * 0.72, y: h * (0.42 + Double(i) * 0.3)))
        context.stroke(wave, with: .color(accent.opacity(0.18)), lineWidth: 1)
      }
      for (x, y, r) in [
        (0.55, 0.24, 10.0), (0.93, 0.52, 11), (0.96, 0.40, 4), (0.89, 0.13, 5), (0.51, 0.72, 6),
      ] {
        let a = w * x
        let b = h * y
        var mark = Path()
        mark.move(to: .init(x: a, y: b - r * 1.25))
        for (dx, dy) in [(r, 0.0), (0, r * 1.25), (-r, 0), (0, -r * 1.25)] {
          mark.addQuadCurve(to: .init(x: a + dx, y: b + dy), control: .init(x: a, y: b))
        }
        context.fill(mark, with: .color(accent.opacity(0.6)))
      }
    }.allowsHitTesting(false)
  }
}
struct PortraitHome: View {
  @ObservedObject var s: CompanionState
  @ObservedObject var j: Journal
  @ObservedObject var nav: Navigation
  let host: Host
  @Environment(\.colorScheme) var scheme
  var info: CharacterInfo { s.character }
  var picks: [Take] {
    let all = nav.takes.filter { !$0.system }
    let first = j.value.favorites + ["bond-keepsake", "bond-caress"]
    let ordered = first.compactMap { id in all.first { $0.id == id } } + all
    var used = Set<String>()
    return Array(ordered.filter { used.insert($0.id).inserted }.prefix(4))
  }
  var body: some View {
    VStack(alignment: .leading, spacing: 18) {
      HStack {
        Text(s.l("我的伙伴", "My companion")).font(
          .system(size: 22, weight: .semibold, design: .rounded))
        Spacer()
        Button {
          host.libraryControls.selected = s.config.pack
          nav.page = .library
        } label: {
          Label(s.l("切换角色", "Switch character"), systemImage: "arrow.left.arrow.right")
        }.buttonStyle(.borderless)
      }
      hero
      HStack(spacing: 13) {
        link(
          "heart", s.relation,
          j.value.growing
            ? s.l("相遇第 \(j.value.days) 天", "Day \(j.value.days)") : s.l("暂停记录", "Paused"), .journal,
          1)
        link("clock", s.span(j.value.together), s.l("陪伴时长", "Time together"), .journal, 1)
        link(
          "book.pages", "\(j.value.memories.filter{!$0.pending && !$0.expired}.count)",
          s.l("共同回忆", "Memories"), .journal, 0)
      }
      HStack {
        Text(s.l("点播动作", "Play a motion")).font(.system(size: 17, weight: .semibold))
        Spacer()
        Button {
          nav.page = .shows
        } label: {
          HStack(spacing: 6) {
            Text(s.l("全部动作", "All motions"))
            Image(systemName: "chevron.right").font(.caption)
          }
        }.buttonStyle(.borderless)
      }
      HStack(spacing: 14) {
        ForEach(picks) { take in
          Button {
            host.playFromBook(take.title)
          } label: {
            VStack(spacing: 7) {
              PrintArt(role: info.id, poster: take.poster).frame(height: 105)
              Text(s.takeName(take)).font(.system(size: 13, weight: .medium)).lineLimit(1)
            }.frame(maxWidth: .infinity).padding(.vertical, 11)
              .background(.background.opacity(0.76), in: RoundedRectangle(cornerRadius: 16))
              .overlay(alignment: .topTrailing) {
                Image(systemName: "play.fill").font(.caption2).foregroundStyle(s.accent).padding(12)
              }
          }.buttonStyle(.plain)
        }
        if picks.isEmpty {
          Text(s.l("此角色没有可点播影片", "No on-demand films for this character.")).foregroundStyle(
            .secondary)
        }
      }
    }.padding(27)
  }
  var hero: some View {
    ZStack(alignment: .leading) {
      LinearGradient(
        colors: scheme == .dark
          ? [s.accent.opacity(0.26), s.accent.opacity(0.14)]
          : [s.paper.opacity(0.52), s.paper.opacity(0.94)], startPoint: .leading,
        endPoint: .trailing)
      Orbits(accent: s.accent)
      GeometryReader { g in
        if let path = localArt(petDirectory(info.id), info.cover),
          let img = NSImage(contentsOf: path)
        {
          Image(nsImage: img).resizable().scaledToFit().frame(
            width: g.size.width * 0.43, height: g.size.height * 0.97, alignment: .bottom
          )
          .position(x: g.size.width * 0.762, y: g.size.height * 0.537)
        }
      }
      VStack(alignment: .leading, spacing: 12) {
        Text((s.useEnglish ? info.name : info.nameEN).uppercased()).font(
          .system(size: 12, weight: .semibold, design: .rounded)
        ).tracking(2.5).foregroundStyle(s.accent)
        Text(s.useEnglish ? info.nameEN : info.name).font(
          .system(size: 33, weight: .bold, design: .rounded))
        Text(s.descriptionOf(info)).lineLimit(3).font(.system(size: 14)).lineSpacing(4)
          .foregroundStyle(.secondary).frame(maxWidth: 315, alignment: .leading)
        HStack(spacing: 14) {
          Button {
            host.showChat()
          } label: {
            Label(s.l("和她聊聊", "Chat"), systemImage: "bubble.left.fill")
          }.buttonStyle(.borderedProminent)
          Button {
            nav.journalTab = 2
            nav.page = .journal
          } label: {
            Text(s.l("陪伴习惯", "Habits"))
          }.buttonStyle(.bordered)
          Button {
            s.settingsTab = "聊天"
            nav.page = .settings
          } label: {
            Text(s.l("人设", "Persona"))
          }.buttonStyle(.borderless)
        }.controlSize(.large).padding(.top, 7)
      }.padding(.leading, 30)
    }.frame(minHeight: 240, maxHeight: 356).clipShape(RoundedRectangle(cornerRadius: 23))
  }
  func link(_ icon: String, _ title: String, _ caption: String, _ page: Destination, _ tab: Int)
    -> some View
  {
    Button {
      nav.journalTab = tab
      nav.page = page
    } label: {
      HStack(spacing: 11) {
        Image(systemName: icon).font(.system(size: 17)).foregroundStyle(s.accent)
          .frame(width: 37, height: 37).background(s.accent.opacity(0.10), in: Circle())
        VStack(alignment: .leading, spacing: 4) {
          Text(title).font(.headline).lineLimit(1).minimumScaleFactor(0.8)
          Text(caption).font(.caption).foregroundStyle(.secondary)
        }
        Spacer()
        Image(systemName: "chevron.right").font(.caption2).foregroundStyle(.tertiary)
      }.padding(14).background(.background.opacity(0.78), in: RoundedRectangle(cornerRadius: 14))
    }.buttonStyle(.plain)
  }
}
struct PrintArt: View {
  let role: String, poster: String
  var body: some View {
    if let u = localArt(petDirectory(role), poster), let image = NSImage(contentsOf: u) {
      Image(nsImage: image).resizable().scaledToFit()
    }
  }
}
