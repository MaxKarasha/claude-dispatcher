"""Чи заблокований екран Мака (CoreGraphics через ctypes, без сторонніх бібліотек)."""

from __future__ import annotations

import ctypes
import ctypes.util


def is_locked() -> bool:
    """True, якщо екран заблокований. За будь-якої помилки — False."""
    try:
        cg = ctypes.CDLL(ctypes.util.find_library("CoreGraphics"))
        cf = ctypes.CDLL(ctypes.util.find_library("CoreFoundation"))
        cg.CGSessionCopyCurrentDictionary.restype = ctypes.c_void_p
        cf.CFStringCreateWithCString.restype = ctypes.c_void_p
        cf.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
        cf.CFDictionaryGetValue.restype = ctypes.c_void_p
        cf.CFDictionaryGetValue.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        cf.CFBooleanGetValue.argtypes = [ctypes.c_void_p]
        cf.CFRelease.argtypes = [ctypes.c_void_p]
        d = cg.CGSessionCopyCurrentDictionary()
        if not d:
            return False
        key = cf.CFStringCreateWithCString(None, b"CGSSessionScreenIsLocked", 0x08000100)
        v = cf.CFDictionaryGetValue(d, key)
        locked = bool(v) and bool(cf.CFBooleanGetValue(v))
        cf.CFRelease(key)
        cf.CFRelease(d)
        return locked
    except Exception:
        return False
