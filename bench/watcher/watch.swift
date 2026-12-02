import CoreGraphics
import Foundation
func locked() -> Bool {
  guard let d = CGSessionCopyCurrentDictionary() as? [String: Any] else { return false }
  return (d["CGSSessionScreenIsLocked"] as? Bool) ?? false
}
print(locked() ? "locked" : "unlocked"); fflush(stdout)
while true { _ = locked(); Thread.sleep(forTimeInterval: 2) }
