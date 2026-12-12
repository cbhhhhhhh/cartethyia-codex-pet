// Separate render-load experiment for the isolated app. The system session and
// production app are untouched. This never counts as an unlocked desktop run.
import AppKit

signal(SIGPIPE, SIG_IGN)
let app = NSApplication.shared
let host = Host()
let env = ProcessInfo.processInfo.environment
precondition(env["PET_PLUS_TEST_DISPOSABLE"] == "1")
precondition(Bundle.main.bundleIdentifier == "local.cartethyia.render070")
let folder = URL(fileURLWithPath: env["PET_PLUS_HOME"]!)
precondition(folder.path.contains("/idle070."))
app.setActivationPolicy(.accessory)
app.delegate = host
var timer: Timer?
var previous: FilmPosition?
var seen = 0, changes = 0, running = 0
DispatchQueue.main.asyncAfter(deadline: .now() + 1) {
  // Feed a synthetic active display event into this test instance only.
  host.displayLocked = false
  host.displayAsleep = false
  host.inactiveSession = false
  host.screenStateChanged()
  timer = Timer.scheduledTimer(withTimeInterval: 3.17, repeats: true) { _ in
    seen += 1
    if host.overlay.isVisible, let film = host.sprite.film, film.hasFrame, let pose = film.pose {
      running += 1
      if previous != pose { changes += 1 }
      previous = pose
    }
    let record = ["checks": seen, "presenting": running, "changed": changes]
    if let data = try? JSONSerialization.data(withJSONObject: record) {
      try? data.write(to: folder.appendingPathComponent("renderer.json"), options: .atomic)
    }
  }
}
app.run()
