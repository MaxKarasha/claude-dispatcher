using System.Runtime.InteropServices;
static class N {
  [DllImport("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")] public static extern IntPtr CGSessionCopyCurrentDictionary();
  [DllImport("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")] public static extern IntPtr CFStringCreateWithCString(IntPtr a, string s, uint enc);
  [DllImport("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")] public static extern IntPtr CFDictionaryGetValue(IntPtr d, IntPtr k);
  [DllImport("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")] public static extern bool CFBooleanGetValue(IntPtr b);
  [DllImport("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")] public static extern void CFRelease(IntPtr p);
}
static class P {
  static readonly IntPtr Key = N.CFStringCreateWithCString(IntPtr.Zero, "CGSSessionScreenIsLocked", 0x08000100);
  static bool Locked() { var d = N.CGSessionCopyCurrentDictionary(); if (d == IntPtr.Zero) return false; var v = N.CFDictionaryGetValue(d, Key); var r = v != IntPtr.Zero && N.CFBooleanGetValue(v); N.CFRelease(d); return r; }
  static void Main() { Console.WriteLine(Locked() ? "locked" : "unlocked"); while (true) { Locked(); Thread.Sleep(2000); } }
}
