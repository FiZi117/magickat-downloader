"""Windows only: makes the "Magickat Downloader" shortcuts. setup.bat runs it.

    python shortcut.py            one on the Desktop and a spare in the app's folder
    python shortcut.py <folder>   only one, in that folder

Windows' script tools can't make a shortcut to a folder with letters such as Đ or ć on an English PC, but this
way works with every name.
"""
import ctypes
import os
import sys
from ctypes import HRESULT, POINTER, byref, c_int, c_void_p, c_wchar_p
from pathlib import Path

sys.dont_write_bytecode = True

from taskbar import _guid

NAME = "Magickat Downloader.lnk"
HERE = Path(__file__).resolve().parent


def make(folder, target, arguments, start_in, icon):
    ole32 = ctypes.windll.ole32
    ole32.CoInitialize(None)
    link, file = c_void_p(), c_void_p()

    def call(thing, number, *what):  # HRESULT: an error becomes an OSError by itself
        method = ctypes.cast(thing, POINTER(POINTER(c_void_p))).contents[number]
        return ctypes.WINFUNCTYPE(HRESULT, c_void_p, *(kind for kind, _ in what))(method)(thing, *(value for _, value in what))

    maker, link_kind, file_kind = map(_guid, ("00021401-0000-0000-c000-000000000046",  # ShellLink
                                              "000214f9-0000-0000-c000-000000000046",  # IShellLinkW
                                              "0000010b-0000-0000-c000-000000000046"))  # IPersistFile
    if ole32.CoCreateInstance(byref(maker), None, 1, byref(link_kind), byref(link)) != 0:
        raise OSError("Windows couldn't make a shortcut")
    try:
        call(link, 20, (c_wchar_p, str(target)))                # SetPath
        call(link, 11, (c_wchar_p, arguments))                  # SetArguments
        call(link, 9, (c_wchar_p, str(start_in)))               # SetWorkingDirectory
        call(link, 17, (c_wchar_p, str(icon)), (c_int, 0))      # SetIconLocation
        call(link, 0, (c_void_p, ctypes.addressof(file_kind)), (c_void_p, ctypes.addressof(file)))  # QueryInterface
        try:
            call(file, 6, (c_wchar_p, str(Path(folder) / NAME)), (c_int, 1))  # Save
        finally:
            ctypes.WINFUNCTYPE(ctypes.c_ulong, c_void_p)(ctypes.cast(file, POINTER(POINTER(c_void_p))).contents[2])(file)
    finally:
        ctypes.WINFUNCTYPE(ctypes.c_ulong, c_void_p)(ctypes.cast(link, POINTER(POINTER(c_void_p))).contents[2])(link)


def desktop():
    """Where the Desktop really is, also if OneDrive has moved it."""
    path, which = c_wchar_p(), _guid("b4bfcc3a-db2c-424c-b029-7fe99a87c641")
    if ctypes.windll.shell32.SHGetKnownFolderPath(byref(which), 0, None, byref(path)) != 0:
        raise OSError("Windows doesn't say where the Desktop is")
    return path.value


def main():
    for folder in sys.argv[1:] or (desktop(), HERE):
        make(folder, Path(sys.executable).with_name("pythonw.exe"), "app.py", HERE, HERE / "logo.ico")


if __name__ == "__main__":
    main()
