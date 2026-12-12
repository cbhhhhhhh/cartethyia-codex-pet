import AppKit
import SwiftUI

extension CompanionState {
  func descriptionOf(_ i: CharacterInfo) -> String {
    if !useEnglish { return i.description }
    return [
      "cartethyia":
        "A soft-spoken knight in a cream beret. She keeps a little journal and a pot of tea ready.",
      "lily":
        "A thoughtful perfumer with lilies in her hair. She weaves tiny discoveries into everyday greetings.",
      "phrolova": "A conductor with a quiet smile, a red flower and a fondness for encores.",
      "phoebe": "Sunny and sincere, she likes to leave small wishes for the people around her.",
      "denia": "A mischievous friend who collects sweets and loves a little surprise.",
      "shorekeeper":
        "A gentle listener with a butterfly at her temple and a melody at her fingertips.",
      "sigrika": "A lively, curious friend who brings her own little cheer to every break.",
    ][i.id] ?? i.description
  }
  func takeName(_ t: Take) -> String {
    guard useEnglish else { return t.title }
    let titles = [
      "bond-caress": "Head pats", "bond-poke": "A little poke", "bond-doze": "Nodding off",
      "bond-awaken": "Wake & stretch",
      "bond-peek": "Peek around", "bond-blush": "Blushing", "bond-balance": "Steady again",
      "bond-keepsake": [
        "cartethyia": "Three beats", "lily": "Lily petals", "phrolova": "Curtain call",
        "phoebe": "A blessing", "denia": "Peace sign", "shorekeeper": "Butterfly wings",
        "sigrika": "Cheer up",
      ][config.pack] ?? "Signature",
      "violin": "Violin solo", "write": "Travel notes", "spin": "A twirl", "bow": "A little bow",
      "tea": "Tea break", "flower": "A flower", "heart": "For you", "read": "Read a book",
      "butterfly": "Butterfly", "dance": "Dance", "hug": "Teddy hug", "car": "Toy car",
      "carleft": "Toy car, left", "runleft": "Run left", "walkleft": "Walk left", "bump": "Bump",
      "tap": "Hello", "held": "Lifted", "wait": "Approval", "scarf": "Scarf",
      "sigil": "A little seal",
    ]
    if t.id.hasPrefix("gaze") { return "Gaze " + t.id.suffix(2) }
    return titles[t.id] ?? t.id.capitalized
  }
}

struct CollectionView: View {
  @ObservedObject var s: CompanionState
  @ObservedObject var j: Journal
  @ObservedObject var nav: Navigation
  let host: Host
  let art: Bool
  @CPPState var favorites = false
  @CPPState var group = 0
  @CPPState var search = ""
  @CPPState var chosen = ""
  @CPPState var hover = ""
  var liked: [String] { art ? j.value.art : j.value.favorites }
  var pictures: [PetPicture] {
    s.pictures.filter { p in
      (!favorites || liked.contains(p.id))
        && (search.isEmpty || (p.title + p.id).localizedCaseInsensitiveContains(search))
    }
  }
  var takes: [Take] {
    nav.takes.filter { t in
      let scope = [!t.system, !t.system && t.id.hasPrefix("bond-"), t.system, true][group]
      return scope && (!favorites || liked.contains(t.id))
        && (search.isEmpty
          || (s.takeName(t) + t.title + t.id).localizedCaseInsensitiveContains(search))
    }
  }
  func star(_ id: String) -> some View {
    Button {
      j.update(sync: false) { b in
        var a = art ? b.art : b.favorites
        if a.contains(id) { a.removeAll { $0 == id } } else { a.insert(id, at: 0) }
        if art { b.art = a } else { b.favorites = a }
      }
    } label: {
      Image(systemName: liked.contains(id) ? "heart.fill" : "heart").foregroundStyle(
        liked.contains(id) ? s.accent : Color.secondary
      )
      .frame(width: 24, height: 24)
    }.buttonStyle(.plain).help(s.l("收藏或取消收藏", "Toggle favorite"))
  }
  var body: some View {
    VStack(alignment: .leading, spacing: 17) {
      HStack {
        Text((art ? Destination.art : .shows).title(s)).font(.title2.bold())
        Text("\(art ? pictures.count:takes.count)").foregroundStyle(.secondary)
        Spacer()
        Toggle(isOn: $favorites) { Label(s.l("收藏", "Saved"), systemImage: "heart.fill") }
          .toggleStyle(.button)
        TextField(s.l("搜索", "Search"), text: $search).textFieldStyle(.roundedBorder).frame(
          maxWidth: 150)
      }
      if !art {
        Picker("", selection: $group) {
          Text(s.l("点播", "On demand")).tag(0)
          Text(s.l("专属互动", "Interactions")).tag(1)
          Text(s.l("日常与工作", "System")).tag(2)
          Text(s.l("全部", "All")).tag(3)
        }.pickerStyle(.segmented).labelsHidden()
      }
      HStack(alignment: .top, spacing: 20) {
        ScrollView {
          LazyVGrid(columns: [GridItem(.adaptive(minimum: 122), spacing: 11)], spacing: 11) {
            if art {
              ForEach(pictures) { p in
                cell(p.id, s.useEnglish ? p.id.capitalized : p.title) {
                  if let image = p.thumbnail(size: 160) {
                    Image(nsImage: image).resizable().scaledToFit()
                  }
                }
              }
            } else {
              ForEach(takes) { t in
                cell(t.id, s.takeName(t)) {
                  if hover == t.id {
                    ActionPreview(role: s.config.pack, clip: t.title, revision: s.libraryRevision)
                  } else {
                    PrintArt(role: s.config.pack, poster: t.poster)
                  }
                }
              }
            }
          }
          if art ? pictures.isEmpty : takes.isEmpty {
            Text(s.l("这里还没有内容", "Nothing here yet")).foregroundStyle(.secondary).padding(.top, 36)
          }
        }
        preview.frame(width: 246)
      }
    }.padding(25)
  }
  func cell<V: View>(_ id: String, _ title: String, @ViewBuilder artwork: () -> V) -> some View {
    VStack(spacing: 1) {
      Button {
        chosen = id
      } label: {
        artwork().frame(maxWidth: .infinity).frame(height: 103).contentShape(Rectangle())
      }.buttonStyle(.plain).onHover { enter in
        if !enter {
          if hover == id { hover = "" }
          return
        }
        hover = art ? "" : id
      }
      HStack(spacing: 1) {
        Text(title).lineLimit(1).font(.system(size: 12, weight: .medium))
        Spacer(minLength: 1)
        star(id)
      }.padding(.horizontal, 7)
    }.padding(.vertical, 6).background(
      .background.opacity(0.75), in: RoundedRectangle(cornerRadius: 13)
    )
    .overlay(
      RoundedRectangle(cornerRadius: 13).stroke(
        chosen == id ? s.accent : .primary.opacity(0.05), lineWidth: 1.2))
  }
  var preview: some View {
    VStack(spacing: 14) {
      if art, let p = pictures.first(where: { $0.id == chosen }) ?? pictures.first,
        let image = NSImage(contentsOfFile: p.file)
      {
        Image(nsImage: image).resizable().scaledToFit().frame(height: 207)
        Text(s.useEnglish ? p.id.capitalized : p.title).font(.headline)
        if !s.useEnglish { Text(p.description).font(.callout).foregroundStyle(.secondary) }
        star(p.id)
        HStack {
          Button(s.l("打开原图", "View full size")) {
            NSWorkspace.shared.open(URL(fileURLWithPath: p.file))
          }
          Button(s.l("点播", "Request")) { host.runPetCommand("picture:" + p.id) }.disabled(
            (s.config.offlineLines != true && !host.whisperModelReady) || host.sleeping)
        }
      } else if !art, let t = takes.first(where: { $0.id == chosen }) ?? takes.first {
        ActionPreview(role: s.config.pack, clip: t.title, revision: s.libraryRevision).frame(
          width: 209, height: 210)
        HStack {
          Text(s.takeName(t)).font(.headline)
          star(t.id)
        }
        if !t.system {
          Button {
            host.playFromBook(t.title)
          } label: {
            Label(s.l("在桌面播放", "Play on desktop"), systemImage: "play.fill")
          }
          .buttonStyle(.borderedProminent).disabled(host.sleeping || host.privacy)
        } else {
          Text(s.l("自动触发 · 此处可单独预览", "Automatic · Preview only")).foregroundStyle(.secondary)
        }
        if let url = hdFile(petDirectory(s.config.pack), "films/" + t.id + ".mov") {
          Button(s.l("查看 2K 原片", "Watch in 2K")) { host.filmPreview.open(url, title: t.title) }
        }
      } else {
        Image(systemName: art ? "photo" : "film").font(.largeTitle).foregroundStyle(.secondary)
          .frame(height: 170)
      }
    }.padding(14).frame(maxWidth: .infinity).background(
      s.accent.opacity(0.09), in: RoundedRectangle(cornerRadius: 20))
  }
}
