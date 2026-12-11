VERSION = '0.63.63'
BUILD_CHANNEL = 'experimental'
# Explicit package capability; stable builds never enable research capture.
NATIVE_CAPTURE_RESEARCH = True
CHANNEL_MIN_STABLE = '0.61'
APP_NAME = 'L2 Legacy Tracker'
EXE_NAME = APP_NAME + '.exe'
HELPER_NAME = 'L2 Tracker Updater.exe'
MARKER = 'L2Tracker.install.json'
def zip_name(version=VERSION):
    return f'L2_Legacy_Tracker_v{version}_Windows_x64_Portable.zip'
