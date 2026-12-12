import Foundation

private let englishUI: [String: String] = {
  guard let url = Bundle.main.url(forResource: "en", withExtension: "json"),
    let data = try? Data(contentsOf: url)
  else { return [:] }
  return (try? JSONDecoder().decode([String: String].self, from: data)) ?? [:]
}()
extension CompanionState {
  // Translate interface labels only. Role IDs, routing keys and user-authored content keep their values.
  func ui(_ key: String) -> String { useEnglish ? (englishUI[key] ?? key) : key }
  func menuTitle(_ value: String) -> String {
    guard useEnglish else { return value }
    if value.hasPrefix("和" + character.shortName + "说话") {
      return "Chat with " + character.nameEN + (value.hasSuffix("T") ? "   T" : "")
    }
    if value.hasPrefix("唤醒" + character.shortName) || value.hasPrefix("叫醒" + character.shortName) {
      return "Wake " + character.nameEN
    }
    if value == "收起" + character.shortName { return "Hide " + character.nameEN }
    return ui(value)
  }
}
