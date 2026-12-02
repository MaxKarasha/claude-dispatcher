import ctypes, ctypes.util, time
cg = ctypes.CDLL(ctypes.util.find_library("CoreGraphics"))
cf = ctypes.CDLL(ctypes.util.find_library("CoreFoundation"))
cg.CGSessionCopyCurrentDictionary.restype = ctypes.c_void_p
cf.CFStringCreateWithCString.restype = ctypes.c_void_p
cf.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
cf.CFDictionaryGetValue.restype = ctypes.c_void_p
cf.CFDictionaryGetValue.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
cf.CFBooleanGetValue.argtypes = [ctypes.c_void_p]
cf.CFRelease.argtypes = [ctypes.c_void_p]
KEY = cf.CFStringCreateWithCString(None, b"CGSSessionScreenIsLocked", 0x08000100)
def locked():
    d = cg.CGSessionCopyCurrentDictionary()
    if not d: return False
    v = cf.CFDictionaryGetValue(d, KEY)
    r = bool(v) and bool(cf.CFBooleanGetValue(v))
    cf.CFRelease(d); return r
print("locked" if locked() else "unlocked", flush=True)
while True:
    locked(); time.sleep(2)
