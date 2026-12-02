import { execFile } from "node:child_process";
const locked = () => new Promise(r => execFile("ioreg", ["-n", "Root", "-d1"], (e, out) => r(/CGSSessionScreenIsLocked"\s*=\s*Yes/.test(out || ""))));
console.log((await locked()) ? "locked" : "unlocked");
setInterval(locked, 2000);
