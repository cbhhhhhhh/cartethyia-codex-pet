import AppKit
import SwiftUI

struct CharacterInfo: Decodable, Identifiable {
  let id, name, nameEN, shortName, version, description, persona, cover: String
  var bytes: Int64? = nil
  static let catalogDirectory = Bundle.main.bundleURL.appendingPathComponent("Contents/Resources/character-catalog")
  static let catalog: [Self] = {
    guard let data = try? Data(contentsOf:catalogDirectory.appendingPathComponent("roles.json")) else {return []}
    return (try? JSONDecoder().decode([Self].self,from:data)) ?? []
  }()
  static func read(_ id:String) -> CharacterInfo {
    let root = petDirectory(id)
    if let bytes=try? Data(contentsOf:root.appendingPathComponent("character.json")),
       let info=try? JSONDecoder().decode(Self.self,from:bytes), info.id==id { return info }
    return Self(id:id,name:id,nameEN:id,shortName:id,version:"",description:"Codex 自定义宠物",persona:"你是\(id)。以第一人称自然地说简短中文。",cover:"")
  }
}

func characterVersion(_ string:String) -> [Int]? {
  guard string.range(of:#"^(0|[1-9]\d{0,5})(\.(0|[1-9]\d{0,5})){2}$"#,options:.regularExpression) != nil else { return nil }
  return string.split(separator:".").compactMap{Int($0)}
}

struct RolePreferences: Codable {
  var persona:String, rounds:Int, mapping:[String:String]
  var blockedWords:String?, chatImages:Bool?, whisperImages:Bool?, chatActions:Bool?, chatImageLimit:Int?, randomActions:Bool?
  init(_ config:Config) {
    persona=config.persona; rounds=config.rounds; mapping=config.mapping; blockedWords=config.blockedWords
    chatImages=config.chatImages; whisperImages=config.whisperImages; chatActions=config.chatActions
    chatImageLimit=config.chatImageLimit; randomActions=config.randomActions
  }
  func apply(to config:inout Config) {
    config.persona=persona; config.rounds=rounds; config.mapping=mapping; config.blockedWords=blockedWords
    config.chatImages=chatImages; config.whisperImages=whisperImages; config.chatActions=chatActions
    config.chatImageLimit=chatImageLimit; config.randomActions=randomActions
  }
}
extension Config {
  static func load(_ url:URL) -> Config? {
    guard let data=try? Data(contentsOf:url),
          let overrides=try? JSONSerialization.jsonObject(with:data) as? [String:Any],
          let base=try? JSONEncoder().encode(Config()),
          var values=try? JSONSerialization.jsonObject(with:base) as? [String:Any] else { return nil }
    if overrides["characterSchema"] == nil {
      let backup=url.deletingLastPathComponent().appendingPathComponent("config.before-0.3.0.json")
      if !FileManager.default.fileExists(atPath:backup.path) { try? data.write(to:backup,options:.withoutOverwriting) }
    }
    values.merge(overrides){_,user in user}
    guard let merged=try? JSONSerialization.data(withJSONObject:values), var cfg=try? JSONDecoder().decode(Config.self,from:merged) else { return nil }
    if overrides["characterSchema"]==nil && !["codex","api","off"].contains(cfg.chatSource ?? "") {
      cfg.pendingProviderChoice=true
    }
    if !["codex","api"].contains(cfg.chatSource ?? "") {
      cfg.chatSource="off"; cfg.chat=false
      if !["codex","api"].contains(cfg.whisperSource ?? "") { cfg.whispers=false;cfg.dreams=false }
    }
    if cfg.whisperSource=="local" { cfg.whisperSource="off";cfg.whispers=false;cfg.dreams=false }
    cfg.characterSchema=1
    return cfg
  }
  mutating func select(_ id:String) {
    guard pack != id else { return }
    var saved=rolePreferences ?? [:]
    saved[pack]=RolePreferences(self)
    var defaults=Config()
    defaults.persona=CharacterInfo.read(id).persona
    defaults.migrateWords()
    (saved[id] ?? RolePreferences(defaults)).apply(to:&self)
    pack=id;rolePreferences=saved;pendingPackRestore=nil
  }

  // Older DMGs shipped Lily. Keep her settings in the same per-character
  // preferences and make the new download an explicit, reversible choice.
  mutating func recoverMissingPack(installed:[String],catalog:[String]) -> Bool {
    if let pending=pendingPackRestore,installed.contains(pending) {
      select(pending);pendingPackRestore=nil
      return false
    }
    guard !installed.contains(pack),catalog.contains(pack),installed.contains("cartethyia") else {return false}
    let previous=pack
    select("cartethyia")
    pendingPackRestore=previous
    return true
  }
}

extension CompanionState {
  var character:CharacterInfo { CharacterInfo.read(config.pack) }
  var roleFolder:URL { folder.appendingPathComponent("characters/"+config.pack) }
}

extension Host {
  func chooseCharacter(_ id:String) {
    guard s.packList.contains(id),s.config.pack != id else{return}
    var cfg=s.config
    cfg.select(id)
    s.config=cfg
  }
  func resetCharacterSurface() {
    roleToken=UUID().uuidString
    if s.talking {send(["op":"cancel"])}
    s.talking=false;s.partial="";s.draft="";s.attachment=nil;s.pairs=[];s.pictures=[]
    historyEdits.selected.removeAll();historyEdits.confirmClear=false
    bubbleTimer?.invalidate();pendingReview?.invalidate();bubble?.orderOut(nil)
    galleryPreview?.orderOut(nil);heldSpeech.removeAll();pendingNotices.removeAll();shownNotice=nil;card.message="";card.picture="";card.art=nil
    speech.stopSpeaking(at:.immediate)
    recentPerformances=[];nextRandomShow=0;lastEveryday=""
    stopFlight();lastChatGesture="";lastRandomClip="";terminalUntil=0;overrideUntil=0;nextPose=0
    lastWorkKey="";workCaption="";presentedWork="idle";showingWork=false
  }
  @objc func openLibrary() {
    if libraryWindow == nil {libraryWindow=window("角色库",CharacterLibrary(state:s,host:self,controls:libraryControls))}
    present(libraryWindow)
  }
  func runResource(_ name:String,_ args:[String], progress:((String)->Void)?=nil, completion:@escaping(Bool,String)->Void) {
    let resources=Bundle.main.resourceURL!
    DispatchQueue.global(qos:.userInitiated).async {
      let p=Process(), pipe=Pipe()
      p.executableURL=resources.appendingPathComponent(name=="characters.py" ? "pet-python" : name)
      p.arguments=(name=="characters.py" ? ["-B",resources.appendingPathComponent(name).path] : [])+args
      p.standardOutput=pipe;p.standardError=pipe
      do {
        if progress != nil {p.environment=ProcessInfo.processInfo.environment.merging(["PET_PLUS_PROGRESS":"1"]){_,new in new}}
        try p.run()
        var bytes=Data()
        while true {
          let chunk=pipe.fileHandleForReading.availableData
          if chunk.isEmpty {break}
          bytes.append(chunk)
          while progress != nil,bytes.starts(with:Data("PROGRESS ".utf8)),let end=bytes.firstIndex(of:10) {
            let message=String(decoding:bytes[..<end].dropFirst(9),as:UTF8.self)
            bytes.removeSubrange(...end)
            DispatchQueue.main.async {progress?(message)}
          }
        }
        p.waitUntilExit()
        let msg=String(decoding:bytes,as:UTF8.self).trimmingCharacters(in:.whitespacesAndNewlines)
        DispatchQueue.main.async {completion(p.terminationStatus==0,msg)}
      } catch {DispatchQueue.main.async {completion(false,error.localizedDescription)}}
    }
  }
}

// Previews use a separate Sprite and Core Animation layer. No working pet events or positioning are touched.
struct ActionPreview:NSViewRepresentable {
  var role:String,clip:String,revision:Int
  final class Coordinator {var key=""}
  func makeCoordinator()->Coordinator {Coordinator()}
  func makeNSView(context:Context)->Sprite {Sprite(frame:.init(x:0,y:0,width:168,height:182))}
  func updateNSView(_ view:Sprite,context:Context) {
    let key=petDirectory(role).path+"#"+String(revision)
    if context.coordinator.key != key {
      context.coordinator.key=key
      _=view.load(role)
    }
    if !clip.isEmpty && view.activeClip?.key != clip { _=view.playClip(clip,loop:true) }
    view.refreshClipLayer(visible:true)
  }
  static func dismantleNSView(_ view:Sprite,coordinator:Coordinator) {view.refreshClipLayer(visible:false)}
}
final class LibraryControls:ObservableObject {
  @Published var selected=""
  @Published var action=""
  @Published var feedback=""
  @Published var available=""
  @Published var busy=false
  @Published var revision=0
}
struct CharacterLibrary:View {
  @ObservedObject var state:CompanionState
  let host:Host
  @ObservedObject var controls:LibraryControls
  var chosen:String {controls.selected.isEmpty ? state.config.pack : controls.selected}
  var body:some View {
    let local = state.packList
    let installed = local.contains(chosen)
    let remote = CharacterInfo.catalog.filter { !local.contains($0.id) }
    let info = remote.first(where:{ $0.id==chosen }) ?? CharacterInfo.read(chosen)
    let root = installed ? petDirectory(chosen) : CharacterInfo.catalogDirectory
    let entries = installed ? (try? Data(contentsOf:root.appendingPathComponent("repertoire.json"))).flatMap{try? JSONSerialization.jsonObject(with:$0) as? [[String:Any]]} ?? [] : []
    let titles=entries.compactMap{$0["title"] as? String}
    let current=titles.contains(controls.action) ? controls.action : titles.first ?? ""
    let classic=classicPetDirectory(chosen)
    let fallback=FileManager.default.fileExists(atPath:classic.appendingPathComponent("character.json").path)
    let old=root.standardizedFileURL.path==classic.standardizedFileURL.path
    let movies=entries.first(where:{$0["title"] as? String == current})?["master"] as? String
    return HStack(spacing:0) {
      VStack(alignment:.leading,spacing:10) {
        ScrollView {
          VStack(alignment:.leading,spacing:4) {
            Text("已安装").font(.caption).foregroundStyle(.secondary)
            ForEach(local,id:\.self) { id in
              roleButton(CharacterInfo.read(id),root:petDirectory(id),installed:true)
            }
            if !remote.isEmpty {
              Text("可下载").font(.caption).foregroundStyle(.secondary).padding(.top,8)
              ForEach(remote) { meta in roleButton(meta,root:CharacterInfo.catalogDirectory,installed:false) }
            }
          }
        }
        Button("导入本地角色包…"){importPack()}.disabled(controls.busy)
      }.frame(width:173).padding(14)
      Divider()
      VStack(alignment:.leading,spacing:12) {
        HStack {
          Text(info.name).font(.title.bold());Text(info.nameEN).foregroundStyle(.secondary);Spacer()
          Text(info.version).font(.caption.monospacedDigit()).foregroundStyle(.secondary)
        }
        Text(info.description).font(.callout).lineLimit(3).fixedSize(horizontal:false,vertical:true)
        if installed {
          ActionPreview(role:chosen,clip:current,revision:controls.revision)
            .frame(width:220,height:225).frame(maxWidth:.infinity)
          HStack {
            Picker("动作预览",selection:Binding(get:{current},set:{controls.action=$0})) {
              ForEach(titles,id:\.self){Text($0).tag($0)}
            }.disabled(titles.isEmpty)
            if let movies,let file=localArt(root,movies),file.pathExtension=="mov" {
              Button("查看 2K 原片") {host.filmPreview.open(file,title:current)}
            }
          }
          if fallback {
            HStack {
              Text(old ? "正在使用经典动画" : "整段动画 · 24 帧/秒").font(.caption).foregroundStyle(.secondary)
              Spacer()
              Button(old ? "切回新版" : "使用经典版") {manage(old ? "latest" : "classic",chosen)}
                .disabled(controls.busy)
                .help("只切换动画版本，人设与对话记录保留。使用此角色的其他窗口重新打开后生效。")
            }
          }
        } else if let cover=NSImage(contentsOf:root.appendingPathComponent(info.cover)) {
          Image(nsImage:cover).resizable().scaledToFit().frame(height:225).frame(maxWidth:.infinity)
        }
        if installed {
          HStack {
            Button(state.config.pack==chosen ? "使用中" : "切换到"+info.shortName){host.chooseCharacter(chosen)}
              .disabled(state.config.pack==chosen || controls.busy)
            if !info.version.isEmpty && !old {
              Button(controls.available.isEmpty ? "检查角色更新" : "更新至 "+controls.available) {
                manage(controls.available.isEmpty ? "check" : "update",chosen)
              }.disabled(controls.busy)
            }
          }
        } else {
          let restoring=state.config.pendingPackRestore==chosen
          if restoring {
            Text("升级后这位伙伴改为单独下载。人设和聊天已保留，下载或导入后会自动切回。")
              .font(.callout).fixedSize(horizontal:false,vertical:true)
          }
          if let bytes=info.bytes {
            Text("下载约 "+ByteCountFormatter.string(fromByteCount:bytes,countStyle:.file))
              .font(.caption).foregroundStyle(.secondary)
          }
          HStack {
            Button(restoring ? "下载并切回"+info.shortName : "下载角色包"){manage("download",chosen)}
              .keyboardShortcut(.defaultAction)
            if restoring {
              Button("继续使用卡提"){state.config.pendingPackRestore=nil}
            }
          }.disabled(controls.busy)
        }
        if controls.busy {ProgressView().controlSize(.small)}
        if !controls.feedback.isEmpty {
          Text(controls.feedback).font(.caption).textSelection(.enabled)
            .lineLimit(3).help(controls.feedback)
        }
      }.padding(18).frame(maxWidth:.infinity,alignment:.leading)
    }.frame(minWidth:646,minHeight:550)
  }
  func roleButton(_ meta:CharacterInfo,root:URL,installed:Bool) -> some View {
    Button {
      controls.selected=meta.id;controls.action="";controls.feedback="";controls.available=""
    } label: {
      HStack {
        if let image=NSImage(contentsOf:root.appendingPathComponent(meta.cover)) {
          Image(nsImage:image).resizable().scaledToFit().frame(width:38,height:42)
        }
        VStack(alignment:.leading) {
          Text(meta.name)
          Text(meta.version.isEmpty ? "自定义宠物" : "v"+meta.version).font(.caption).foregroundStyle(.secondary)
        }
        Spacer()
        if state.config.pack==meta.id {Image(systemName:"checkmark.circle.fill").accessibilityLabel("使用中")}
        else if !installed {Image(systemName:"arrow.down.circle").accessibilityLabel("可下载")}
      }.padding(6).background(chosen==meta.id ? Color.accentColor.opacity(0.15) : .clear,in:RoundedRectangle(cornerRadius:9))
    }.buttonStyle(.plain).disabled(controls.busy)
  }
  func importPack() {
    let panel=NSOpenPanel();panel.allowsMultipleSelection=false
    panel.message="选择 .petpack 角色包"
    if panel.runModal() == .OK,let file=panel.url { manage("import",file.path) }
  }
  func manage(_ op:String,_ value:String) {
    controls.busy=true;controls.feedback=["download","update"].contains(op) ? "正在读取角色目录…" : ""
    host.runResource("characters.py",[op=="download" ? "update" : op,value],progress:{controls.feedback=$0}) { ok,text in
      controls.busy=false
      guard ok,let data=text.data(using:.utf8),let obj=try? JSONSerialization.jsonObject(with:data) as? [String:Any] else {controls.feedback=text;return}
      if op=="check" {
        let remote=obj["available"] as? String ?? "", current=obj["current"] as? String ?? ""
        controls.available=(characterVersion(current) ?? []).lexicographicallyPrecedes(characterVersion(remote) ?? []) ? remote : ""
        controls.feedback=controls.available.isEmpty ? "已是最新角色版本（\(current)）。" : "可单独更新到 \(remote)。"
      } else {
        if let id=obj["id"] as? String {controls.selected=id}
        let updated=obj["id"] as? String ?? value
        let restoring=updated==state.config.pendingPackRestore && state.packList.contains(updated)
        if restoring {
          host.chooseCharacter(updated)
        } else if updated==state.config.pack {host.resetCharacterSurface();host.currentPack="";host.apply()}
        controls.revision+=1;state.libraryRevision+=1;controls.available="";controls.action=""
        if restoring {
          controls.feedback="已切回"+state.character.shortName+"，可以继续之前的对话。"
        } else {
          switch op {
          case "classic","latest": controls.feedback="动画版本已切换，人设和聊天记录已保留。"
          case "import": controls.feedback="角色包已导入。"
          case "download": controls.feedback="角色包已下载，可以切换角色。"
          default: controls.feedback="角色包已更新。"
          }
        }
      }
    }
  }
}
