"""Where keys are read from. They are never printed, logged or stored."""
import os
import sys


def secret(name):
    """From the environment, or from the Windows user settings when the program was started before the key was saved."""
    v = os.environ.get(name)
    if not v and sys.platform == "win32":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                v = winreg.QueryValueEx(k, name)[0]
        except OSError:
            v = None
    return v
