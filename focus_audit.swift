// Passive macOS foreground observer for one Stardew process during a bounded run.
// Standard output is a JSONL timeline for the connection auditor.
import AppKit

@MainActor final class FocusAudit: NSObject {
    let pid: pid_t
    let clock = ISO8601DateFormatter()
    var previous: String?
    var lastWrite = ProcessInfo.processInfo.systemUptime

    init(pid: pid_t) {
        self.pid = pid
        clock.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        clock.timeZone = TimeZone(secondsFromGMT: 0)
    }

    /// Write a UTC observation to stdout. Only the target's foreground status is
    /// retained so unrelated applications never appear in the audit log.
    func emit(_ event: String, state: String, reason: String? = nil) {
        var row: [String: Any] = ["utc": clock.string(from: Date()), "pid": pid,
                                  "event": event, "focus": state]
        if let reason = reason { row["reason"] = reason }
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
        if let front = NSWorkspace.shared.frontmostApplication {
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
// One-shot checks use the same native identity and focus readings as the audit.
if args.count == 3 && (args[1] == "--check" || args[1] == "--activate") {
    guard let pid = Int32(args[2]), pid > 0 else { exit(2) }
    let audit = FocusAudit(pid: pid)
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
