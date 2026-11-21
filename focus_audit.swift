// Passive macOS foreground observer for one Stardew process during a bounded run.
// Standard output is a JSONL timeline for the connection auditor.
import AppKit
import CoreGraphics

@MainActor final class FocusAudit: NSObject {
    let pid: pid_t
    let clock = ISO8601DateFormatter()
    var previous: String?
    var lastWrite = ProcessInfo.processInfo.systemUptime
    let includeForegroundIdentity: Bool
    var foregroundApplication: NSRunningApplication?

    init(pid: pid_t, includeForegroundIdentity: Bool = false) {
        self.pid = pid
        self.includeForegroundIdentity = includeForegroundIdentity
        clock.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        clock.timeZone = TimeZone(secondsFromGMT: 0)
    }

    /// Write foreground status. Startup checks may include the active application's
    /// process and bundle identifiers, but never window titles or document contents.
    func emit(_ event: String, state: String, reason: String? = nil) {
        var row: [String: Any] = ["utc": clock.string(from: Date()), "pid": pid,
                                  "event": event, "focus": state]
        if let reason = reason { row["reason"] = reason }
        if includeForegroundIdentity, let front = foregroundApplication {
            row["foreground_pid"] = front.processIdentifier
            row["foreground_bundle_id"] = front.bundleIdentifier
        }
        do {
            var data = try JSONSerialization.data(withJSONObject: row, options: [.sortedKeys])
            data.append(0x0A)
            try FileHandle.standardOutput.write(contentsOf: data)
        } catch {
            fputs("Could not write the focus audit.\n", stderr)
            exit(1)
        }
        lastWrite = ProcessInfo.processInfo.systemUptime
    }

    /// Sample the workspace and emit changes or a five-second heartbeat. An
    /// unavailable reading is distinct from seeing a different foreground PID.
    func sample() {
        let state: String
        foregroundApplication = NSWorkspace.shared.frontmostApplication
        if let front = foregroundApplication {
            state = front.processIdentifier == pid ? "foreground" : "background"
        } else {
            state = "unknown"
        }
        if state != previous {
            emit(previous == nil ? "start" : "change", state: state)
        } else if ProcessInfo.processInfo.systemUptime - lastWrite >= 5 {
            emit("heartbeat", state: state)
        }
        previous = state
    }

    @objc func didActivate(_ notification: Notification) { sample() }
}

let args = CommandLine.arguments
// Inventory only the target's windows. Screen identity survives primary-display changes.
if args.count == 3 && args[1] == "--display" {
    guard let pid = Int32(args[2]), pid >= 0 else { exit(2) }
    let mainHeight = NSScreen.screens.first?.frame.height ?? 0
    let screens: [[String: Any]] = NSScreen.screens.enumerated().compactMap { index, screen in
        guard let number = screen.deviceDescription[NSDeviceDescriptionKey("NSScreenNumber")] as? NSNumber else { return nil }
        return ["index": index, "builtin": CGDisplayIsBuiltin(number.uint32Value) != 0,
                "bounds_top_left": [screen.frame.minX, mainHeight - screen.frame.maxY,
                                    screen.frame.width, screen.frame.height]]
    }
    let entries = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
    let windows: [[String: Any]] = entries.compactMap { entry in
        guard pid > 0, (entry[kCGWindowOwnerPID as String] as? NSNumber)?.int32Value == pid,
              let bounds = entry[kCGWindowBounds as String] as? [String: Any] else { return nil }
        return ["bounds": bounds, "layer": entry[kCGWindowLayer as String] ?? -1]
    }
    let data = try JSONSerialization.data(withJSONObject: ["pid": pid, "screens": screens, "windows": windows], options: [.sortedKeys])
    print(String(data: data, encoding: .utf8)!)
    exit(0)
}
// One-shot checks use the same native identity and focus readings as the audit.
if args.count == 3 && ["--check", "--check-startup", "--activate"].contains(args[1]) {
    guard let pid = Int32(args[2]), pid > 0 else { exit(2) }
    let audit = FocusAudit(pid: pid, includeForegroundIdentity: args[1] == "--check-startup")
    guard let target = NSRunningApplication(processIdentifier: pid),
          target.bundleIdentifier == "com.concernedape.stardewvalley", !target.isTerminated else {
        audit.emit("end", state: "unknown", reason: "target_unavailable")
        exit(1)
    }
    if args[1] == "--activate" {
        target.activate(options: [])
        let deadline = ProcessInfo.processInfo.systemUptime + 2
        while NSWorkspace.shared.frontmostApplication?.processIdentifier != pid &&
              ProcessInfo.processInfo.systemUptime < deadline {
            RunLoop.main.run(until: Date(timeIntervalSinceNow: 0.05))
        }
    }
    audit.sample()
    exit(audit.previous == "foreground" ? 0 : 1)
}
guard args.count == 3, let pid = Int32(args[1]), pid > 0,
      let seconds = Int(args[2]), seconds > 0 else {
    fputs("Usage: focus_audit GAME_PID MAX_SECONDS\n", stderr)
    exit(2)
}
let audit = FocusAudit(pid: pid)
guard let target = NSRunningApplication(processIdentifier: pid),
      target.bundleIdentifier == "com.concernedape.stardewvalley", !target.isTerminated else {
    audit.emit("end", state: "unknown", reason: "target_unavailable")
    exit(1)
}

let deadline = ProcessInfo.processInfo.systemUptime + Double(seconds)
var stopReason: String?
// Run shutdown handlers on the main queue, serialized with observations.
let stops = [SIGINT, SIGTERM].map { number -> DispatchSourceSignal in
    signal(number, SIG_IGN)
    let source = DispatchSource.makeSignalSource(signal: number, queue: .main)
    source.setEventHandler { stopReason = "interrupted" }
    source.resume()
    return source
}
let center = NSWorkspace.shared.notificationCenter
center.addObserver(audit, selector: #selector(FocusAudit.didActivate(_:)),
                   name: NSWorkspace.didActivateApplicationNotification, object: nil)
audit.sample()
while stopReason == nil && !target.isTerminated && ProcessInfo.processInfo.systemUptime < deadline {
    RunLoop.main.run(until: Date(timeIntervalSinceNow: 0.25))
    if !target.isTerminated { audit.sample() }
}
center.removeObserver(audit)
audit.emit("end", state: target.isTerminated ? "unknown" : audit.previous ?? "unknown",
           reason: target.isTerminated ? "game_exited" : stopReason ?? "time_limit")
